import { test } from 'node:test';
import assert from 'node:assert/strict';
import { evaluate } from './audit-gate.mjs';

const advisory = (severity, ghsa) => ({
  source: 1,
  title: 'a problem',
  severity,
  url: `https://github.com/advisories/${ghsa}`,
});
const report = (...vias) => ({ vulnerabilities: { pkg: { severity: 'high', via: vias } } });
const today = new Date('2026-12-01T00:00:00Z');

test('blocks high and critical advisories', () => {
  assert.equal(evaluate(report(advisory('high', 'GHSA-aaaa')), { npm: [] }, today).length, 1);
  assert.equal(evaluate(report(advisory('critical', 'GHSA-bbbb')), { npm: [] }, today).length, 1);
});

test('ignores moderate and low advisories and package-name references', () => {
  assert.deepEqual(
    evaluate(report(advisory('moderate', 'GHSA-cccc'), 'other-pkg'), { npm: [] }, today),
    [],
  );
});

test('an unexpired allowlist entry accepts the advisory', () => {
  const allow = { npm: [{ id: 'GHSA-aaaa', package: 'pkg', expires: '2026-12-31' }] };
  assert.deepEqual(evaluate(report(advisory('high', 'GHSA-aaaa')), allow, today), []);
});

test('an expired allowlist entry fails even with no matching advisory', () => {
  const allow = { npm: [{ id: 'GHSA-aaaa', package: 'pkg', expires: '2026-11-30' }] };
  const problems = evaluate({ vulnerabilities: {} }, allow, today);
  assert.equal(problems.length, 1);
  assert.match(problems[0], /expired/);
});
