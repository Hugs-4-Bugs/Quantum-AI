import { createServer } from 'node:http';
import { createHash, randomBytes } from 'node:crypto';
import type { Page } from 'playwright';

export interface GoogleBrowserIdentity {
  email: string;
  sub: string;
}

export function createPkceChallenge(verifier: string): string {
  if (!verifier || verifier.length < 43) throw new Error('Google OAuth PKCE verifier is invalid.');
  return createHash('sha256').update(verifier).digest('base64url');
}

export function parseGoogleOAuthCallback(callbackUrl: string, expectedState: string): string {
  const callback = new URL(callbackUrl, 'http://127.0.0.1');
  if (callback.pathname !== '/') throw new Error('Google OAuth callback path is invalid.');
  if (!expectedState || callback.searchParams.get('state') !== expectedState) {
    throw new Error('Google OAuth state validation failed.');
  }
  if (callback.searchParams.get('error')) throw new Error('Google authorization was declined.');
  const code = callback.searchParams.get('code');
  if (!code) throw new Error('Google did not return an authorization code.');
  return code;
}

export function validateGoogleUserInfo(
  userInfo: { sub?: string; email?: string; email_verified?: boolean },
  expectedEmail: string,
): GoogleBrowserIdentity {
  const email = (userInfo.email || '').trim().toLowerCase();
  if (userInfo.email_verified !== true || email !== expectedEmail.trim().toLowerCase() || !userInfo.sub) {
    throw new Error('The Vexa provisioning browser is not authenticated as the approved, verified Google account.');
  }
  return identity;
}

/**
 * Complete a least-privilege Google OIDC authorization in the SAME Playwright
 * persistent context used for Vexa provisioning. A separate system-browser OAuth
 * token is not accepted as proof of the browser profile identity.
 */
export async function verifyGoogleIdentityInProvisioningContext(
  page: Page,
  expectedEmail: string,
): Promise<GoogleBrowserIdentity> {
  const clientId = process.env.QUANTUM_GOOGLE_CLIENT_ID || '';
  const clientSecret = process.env.QUANTUM_GOOGLE_CLIENT_SECRET || '';
  const expected = expectedEmail.trim().toLowerCase();
  if (!clientId.endsWith('.apps.googleusercontent.com') || !clientSecret || !expected) {
    throw new Error('Google Desktop OAuth client and expected email must be configured for same-context identity verification.');
  }

  const state = randomBytes(32).toString('base64url');
  const verifier = randomBytes(48).toString('base64url');
  const challenge = createPkceChallenge(verifier);
  let resolveCode!: (code: string) => void;
  let rejectCode!: (error: Error) => void;
  const codePromise = new Promise<string>((resolve, reject) => {
    resolveCode = resolve;
    rejectCode = reject;
  });

  const server = createServer((request, response) => {
    try {
      const callback = new URL(request.url || '/', 'http://127.0.0.1');
      const code = parseGoogleOAuthCallback(callback.toString(), state);
      response.writeHead(200, {
        'Cache-Control': 'no-store, max-age=0',
        'Content-Type': 'text/plain; charset=utf-8',
        'Referrer-Policy': 'no-referrer',
      }).end('Google identity verification received. Return to the Quantum-AI provisioning terminal.');
      resolveCode(code);
    } catch {
      response.writeHead(400, { 'Cache-Control': 'no-store' }).end('Invalid OAuth callback.');
      rejectCode(new Error('Google OAuth callback was invalid.'));
    }
  });

  await new Promise<void>((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', () => resolve());
  });

  const address = server.address();
  if (!address || typeof address === 'string') {
    server.close();
    throw new Error('Could not open the local Google OAuth callback.');
  }
  const redirectUri = 'http://127.0.0.1:' + address.port + '/';
  const authorize = new URL('https://accounts.google.com/o/oauth2/v2/auth');
  authorize.search = new URLSearchParams({
    client_id: clientId,
    redirect_uri: redirectUri,
    response_type: 'code',
    scope: 'openid email',
    state,
    code_challenge: challenge,
    code_challenge_method: 'S256',
    access_type: 'online',
    prompt: 'select_account',
  }).toString();

  let code: string;
  try {
    try {
      await page.goto(authorize.toString(), { waitUntil: 'domcontentloaded', timeout: 60_000 });
    } catch {
      // A browser navigation can report an aborted redirect after the loopback callback
      // has already arrived. The callback promise is the authoritative completion signal.
    }
    let timeout: ReturnType<typeof setTimeout> | undefined;
    try {
      code = await Promise.race([
        codePromise,
        new Promise<string>((_, reject) => { timeout = setTimeout(() => reject(new Error('Google identity authorization timed out.')), 180_000); }),
      ]);
    } finally {
      if (timeout) clearTimeout(timeout);
    }
  } finally {
    server.close();
  }

  const tokenResponse = await fetch('https://oauth2.googleapis.com/token', {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({
      client_id: clientId,
      client_secret: clientSecret,
      code,
      code_verifier: verifier,
      redirect_uri: redirectUri,
      grant_type: 'authorization_code',
    }),
  });
  if (!tokenResponse.ok) throw new Error('Google OAuth token exchange failed (HTTP ' + tokenResponse.status + ').');
  const token = await tokenResponse.json() as { access_token?: string };
  if (!token.access_token) throw new Error('Google OAuth token exchange returned no access token.');

  const userInfoResponse = await fetch('https://openidconnect.googleapis.com/v1/userinfo', {
    headers: { Authorization: 'Bearer ' + token.access_token, Accept: 'application/json' },
  });
  if (!userInfoResponse.ok) throw new Error('Google OIDC userinfo verification failed (HTTP ' + userInfoResponse.status + ').');
  const userInfo = await userInfoResponse.json() as { sub?: string; email?: string; email_verified?: boolean };
  const identity = validateGoogleUserInfo(userInfo, expected);
  const email = identity.email;
  // The OAuth callback leaves the Playwright page on the local callback URL. Return
  // to Google's account page in the SAME persistent context before login.ts performs
  // its cookie + visible-account validation; otherwise that check reads callback text.
  await returnToAndVerifyGoogleAccount(page, email);
  return { email, sub: userInfo.sub };
}

export async function returnToAndVerifyGoogleAccount(page: Page, expectedEmail: string): Promise<void> {
  const expected = expectedEmail.trim().toLowerCase();
  await page.goto('https://myaccount.google.com/', {
    waitUntil: 'domcontentloaded',
    timeout: 60_000,
  });
  const bodyText = await page.locator('body').innerText({ timeout: 10_000 });
  const visibleEmails = Array.from(new Set(
    (bodyText.match(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi) || [])
      .map((value) => value.toLowerCase()),
  ));
  if (visibleEmails.length !== 1 || visibleEmails[0] !== expected) {
    throw new Error('The restored Google browser page does not visibly identify exactly the approved account.');
  }
}
