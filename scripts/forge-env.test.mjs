// node --test scripts/*.test.mjs
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { environmentFile } from './forge-env.mjs';

const parse = (contents) =>
  JSON.parse(contents.slice(contents.indexOf('= {') + 2).replace(/;\s*$/, ''));

test('writes the API and root domain when FORGE_API_BASE_URL is set', () => {
  const result = environmentFile('learner', {
    FORGE_API_BASE_URL: ' https://api.staging.soteriaforge.com/// ',
    FORGE_ROOT_DOMAIN: 'staging.soteriaforge.com',
  });
  assert.equal(result.file, 'apps/learner/src/environments/environment.ts');
  assert.deepEqual(parse(result.contents), {
    production: true,
    apiBaseUrl: 'https://api.staging.soteriaforge.com',
    rootDomain: 'staging.soteriaforge.com',
  });
  assert.match(result.contents, /AssuranceEnvironment/);
});

test('defaults the root domain', () => {
  const result = environmentFile('admin', { FORGE_API_BASE_URL: 'https://api.soteriaforge.com' });
  assert.equal(parse(result.contents).rootDomain, 'soteriaforge.com');
});

test('keeps the committed file when nothing is set', () => {
  assert.equal(environmentFile('learner', {}), null);
  assert.equal(environmentFile('learner', { FORGE_API_BASE_URL: '   ' }), null);
});

test('rejects an API URL without a scheme', () => {
  assert.throws(
    () => environmentFile('learner', { FORGE_API_BASE_URL: 'api.soteriaforge.com' }),
    /https:\/\//,
  );
});

test('storefront needs the root domain and keeps its own type', () => {
  assert.equal(environmentFile('storefront', { FORGE_API_BASE_URL: 'https://x.test' }), null);
  const result = environmentFile('storefront', { FORGE_ROOT_DOMAIN: 'staging.soteriaforge.com' });
  assert.match(result.contents, /StorefrontEnvironment/);
  assert.deepEqual(parse(result.contents), {
    production: true,
    rootDomain: 'staging.soteriaforge.com',
    contactEmail: 'sales@staging.soteriaforge.com',
    apiBaseUrl: 'https://api.staging.soteriaforge.com',
  });
});

test('storefront takes an explicit API origin for its contact form', () => {
  const result = environmentFile('storefront', {
    FORGE_ROOT_DOMAIN: 'forge.trainovate.ai',
    FORGE_API_BASE_URL: 'https://api.forge.trainovate.ai/',
  });
  assert.equal(parse(result.contents).apiBaseUrl, 'https://api.forge.trainovate.ai');
});

test('adds the Sentry DSN and environment name when set', () => {
  const result = environmentFile('learner', {
    FORGE_API_BASE_URL: 'https://api.soteriaforge.com',
    FORGE_SENTRY_DSN: ' https://abc@o1.ingest.us.sentry.io/456 ',
    FORGE_ENVIRONMENT: 'production',
  });
  const env = parse(result.contents);
  assert.equal(env.sentryDsn, 'https://abc@o1.ingest.us.sentry.io/456');
  assert.equal(env.name, 'production');
});

test('rejects a malformed Sentry DSN', () => {
  assert.throws(
    () =>
      environmentFile('learner', {
        FORGE_API_BASE_URL: 'https://api.soteriaforge.com',
        FORGE_SENTRY_DSN: 'not-a-dsn',
      }),
    /FORGE_SENTRY_DSN/,
  );
});

test('storefront carries the Sentry DSN and environment name when set', () => {
  const result = environmentFile('storefront', {
    FORGE_ROOT_DOMAIN: 'soteriaforge.online',
    FORGE_SENTRY_DSN: 'https://abc123@o1.ingest.us.sentry.io/456',
    FORGE_ENVIRONMENT: 'production',
  });
  const env = parse(result.contents);
  assert.equal(env.sentryDsn, 'https://abc123@o1.ingest.us.sentry.io/456');
  assert.equal(env.name, 'production');
});

test('storefront rejects a malformed Sentry DSN', () => {
  assert.throws(
    () =>
      environmentFile('storefront', {
        FORGE_ROOT_DOMAIN: 'soteriaforge.online',
        FORGE_SENTRY_DSN: 'not-a-dsn',
      }),
    /FORGE_SENTRY_DSN/,
  );
});
