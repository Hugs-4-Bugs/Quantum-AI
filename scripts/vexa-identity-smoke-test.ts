import { mkdtempSync, mkdirSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { AUTH_COOKIES, validateLoggedIn } from './validate';
import {
  createPkceChallenge,
  parseGoogleOAuthCallback,
  returnToAndVerifyGoogleAccount,
  validateGoogleUserInfo,
} from './quantum-ai-identity';

const identity = { email: 'mailtoprabhat72@gmail.com', sub: 'google-subject-123' };
const accountUrl = 'https://myaccount.google.com/';
const receipt = {
  version: 1,
  issuer: 'https://accounts.google.com',
  email: identity.email,
  email_verified: true,
  sub: identity.sub,
  profile_generation: 'profile-generation-1',
};

function makePage(bodyText: string) {
  const cookieName = AUTH_COOKIES.google[0];
  return {
    async goto(_url: string, _options?: unknown) {},
    async waitForTimeout(_ms: number) {},
    url() { return accountUrl; },
    context() {
      return { async cookies() { return [{ name: cookieName, value: 'session-cookie' }]; } };
    },
    locator(_selector: string) {
      return { async innerText(_options?: unknown) { return bodyText; } };
    },
  } as any;
}

async function withReceipt(value: Record<string, unknown>, body: string, expectedIdentity: { email: string; sub: string; profile_generation?: string } = identity) {
  const profileDir = mkdtempSync(join(tmpdir(), 'vexa-identity-'));
  const identityDir = join(profileDir, 'QuantumAI');
  mkdirSync(identityDir, { recursive: true });
  writeFileSync(join(identityDir, 'identity.json'), JSON.stringify(value), { mode: 0o600 });
  try {
    return await validateLoggedIn(makePage(body), 'google', profileDir, expectedIdentity);
  } finally {
    rmSync(profileDir, { recursive: true, force: true });
  }
}

function testOAuthProtocolValidation() {
  const verifier = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_';
  const challenge = createPkceChallenge(verifier);
  if (!challenge || challenge === verifier || challenge.length < 40) throw new Error('PKCE S256 challenge was not derived from the verifier.');

  const code = parseGoogleOAuthCallback('http://127.0.0.1/?state=expected-state&code=authorization-code', 'expected-state');
  if (code !== 'authorization-code') throw new Error('valid OAuth callback code was not returned.');

  const rejectedCallbacks = [
    ['http://127.0.0.1/?state=wrong&code=authorization-code', 'expected-state'],
    ['http://127.0.0.1/?state=expected-state&error=access_denied', 'expected-state'],
    ['http://127.0.0.1/?state=expected-state', 'expected-state'],
    ['http://127.0.0.1/not-root?state=expected-state&code=authorization-code', 'expected-state'],
  ];
  for (const [url, state] of rejectedCallbacks) {
    let rejected = false;
    try { parseGoogleOAuthCallback(url, state); } catch { rejected = true; }
    if (!rejected) throw new Error('invalid Google OAuth callback was accepted: ' + url);
  }

  const accepted = validateGoogleUserInfo({ sub: identity.sub, email: identity.email, email_verified: true }, identity.email);
  if (accepted.email !== identity.email || accepted.sub !== identity.sub) throw new Error('verified Google userinfo was not normalized.');
  const rejectedUsers = [
    { sub: identity.sub, email: identity.email, email_verified: false },
    { sub: '', email: identity.email, email_verified: true },
    { sub: identity.sub, email: 'another@example.com', email_verified: true },
  ];
  for (const user of rejectedUsers) {
    let rejected = false;
    try { validateGoogleUserInfo(user, identity.email); } catch { rejected = true; }
    if (!rejected) throw new Error('unverified or mismatched Google userinfo was accepted.');
  }
}

async function testReturnToGoogleAccountPage() {
  let currentUrl = 'http://127.0.0.1:43210/';
  const page = {
    async goto(url: string) { currentUrl = url; },
    url() { return currentUrl; },
    locator(_selector: string) {
      return { async innerText() { return identity.email; } };
    },
  } as any;
  await returnToAndVerifyGoogleAccount(page, identity.email);
  if (currentUrl !== accountUrl) throw new Error('OIDC verification must leave the callback page and return to Google account settings.');

  const wrongPage = {
    async goto(url: string) { currentUrl = url; },
    locator(_selector: string) {
      return { async innerText() { return 'another@example.com'; } };
    },
  } as any;
  let rejected = false;
  try { await returnToAndVerifyGoogleAccount(wrongPage, identity.email); } catch { rejected = true; }
  if (!rejected) throw new Error('wrong visible Google account must be rejected after OIDC callback.');
}

async function main() {
  testOAuthProtocolValidation();
  await testReturnToGoogleAccountPage();
  const valid = await withReceipt(receipt, identity.email);
  if (!valid.loggedIn) throw new Error('matching same-browser identity receipt and visible account must pass');

  const wrongGeneration = await withReceipt(receipt, identity.email, { ...identity, profile_generation: 'replaced-generation' });
  if (wrongGeneration.loggedIn) throw new Error('a receipt from a replaced profile generation must fail.');

  const wrongSub = await withReceipt({ ...receipt, sub: 'different-subject' }, identity.email);
  if (wrongSub.loggedIn) throw new Error('mismatched Google subject must fail');

  const wrongEmail = await withReceipt(receipt, 'another@example.com');
  if (wrongEmail.loggedIn) throw new Error('visible Google account mismatch must fail');

  const ambiguous = await withReceipt(receipt, identity.email + ' recovery@example.com');
  if (ambiguous.loggedIn) throw new Error('ambiguous visible email list must fail closed');

  const missingDir = mkdtempSync(join(tmpdir(), 'vexa-identity-missing-'));
  try {
    const missing = await validateLoggedIn(makePage(identity.email), 'google', missingDir, identity);
    if (missing.loggedIn) throw new Error('missing identity receipt must fail closed');
  } finally {
    rmSync(missingDir, { recursive: true, force: true });
  }

  console.log('PASS: restored Google profile receipt, stable subject and visible account email are required.');
}

main().catch((error) => {
  console.error('FAIL: ' + String(error));
  process.exit(1);
});
