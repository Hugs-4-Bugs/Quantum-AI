import { mkdtempSync, mkdirSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { AUTH_COOKIES, validateLoggedIn } from './validate';

const expected = { email: 'mailtoprabhat72@gmail.com', sub: 'google-subject-123' };
const accountUrl = 'https://myaccount.google.com/';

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

function withReceipt(receipt: Record<string, unknown>, body: string, run: (profileDir: string) => Promise<void>) {
  const profileDir = mkdtempSync(join(tmpdir(), 'vexa-identity-'));
  const identityDir = join(profileDir, 'QuantumAI');
  mkdirSync(identityDir, { recursive: true });
  writeFileSync(join(identityDir, 'identity.json'), JSON.stringify(receipt), { mode: 0o600 });
  return run(profileDir).finally(() => rmSync(profileDir, { recursive: true, force: true }));
}

const baseReceipt = {
  version: 1,
  issuer: 'https://accounts.google.com',
  email: expected.email,
  email_verified: true,
  sub: expected.sub,
  profile_generation: 'profile-generation-1',
};

async function main() {
  const valid = await withReceipt(baseReceipt, expected.email, async (profileDir) =>
    validateLoggedIn(makePage(expected.email), 'google', profileDir, expected));
  if (!valid.loggedIn) throw new Error('matching same-browser identity receipt should pass');

  const wrongSub = await withReceipt({ ...baseReceipt, sub: 'different-subject' }, expected.email, async (profileDir) =>
    validateLoggedIn(makePage(expected.email), 'google', profileDir, expected));
  if (wrongSub.loggedIn) throw new Error('mismatched Google subject must fail');

  const wrongEmail = await withReceipt(baseReceipt, 'another@example.com', async (profileDir) =>
    validateLoggedIn(makePage('another@example.com'), 'google', profileDir, expected));
  if (wrongEmail.loggedIn) throw new Error('visible Google account email mismatch must fail');

  const ambiguous = await withReceipt(baseReceipt, expected.email + ' recovery@example.com', async (profileDir) =>
    validateLoggedIn(makePage(expected.email + ' recovery@example.com'), 'google', profileDir, expected));
  if (ambiguous.loggedIn) throw new Error('ambiguous visible account emails must fail closed');

  const missingDir = mkdtempSync(join(tmpdir(), 'vexa-identity-missing-'));
  try {
    const missing = await validateLoggedIn(makePage(expected.email), 'google', missingDir, expected);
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
