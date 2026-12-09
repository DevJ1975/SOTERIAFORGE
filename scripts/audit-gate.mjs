#!/usr/bin/env node
// Fails when `npm audit --json` reports a high or critical advisory that is not in
// .github/audit-allowlist.json, or when an allowlist entry has expired.
//   npm audit --omit=dev --package-lock-only --json > audit.json
//   node scripts/audit-gate.mjs audit.json
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const BLOCKING = new Set(['high', 'critical']);

export function advisoryId(via) {
  const match = /GHSA-[\w-]+$/.exec(via.url ?? '');
  return match ? match[0] : String(via.source ?? via.title);
}

export function evaluate(report, allowlist, today = new Date()) {
  const accepted = new Map((allowlist.npm ?? []).map((entry) => [entry.id, entry]));
  const problems = [];
  for (const entry of accepted.values()) {
    if (new Date(`${entry.expires}T23:59:59Z`) < today) {
      problems.push(`allowlist entry ${entry.id} (${entry.package}) expired on ${entry.expires}`);
    }
  }
  for (const [name, vuln] of Object.entries(report.vulnerabilities ?? {})) {
    // A string in `via` names another vulnerable package; that package is reported itself.
    for (const via of vuln.via.filter((v) => typeof v === 'object')) {
      if (!BLOCKING.has(via.severity)) continue;
      const id = advisoryId(via);
      if (!accepted.has(id))
        problems.push(`${via.severity}: ${name} ${id} ${via.title ?? ''}`.trim());
    }
  }
  return [...new Set(problems)];
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const report = JSON.parse(readFileSync(process.argv[2], 'utf8'));
  const allowlist = JSON.parse(
    readFileSync(new URL('../.github/audit-allowlist.json', import.meta.url), 'utf8'),
  );
  const problems = evaluate(report, allowlist);
  if (problems.length) {
    console.error(`npm audit gate failed:\n  ${problems.join('\n  ')}`);
    console.error(
      'Fix the dependency, or record a risk acceptance in .github/audit-allowlist.json.',
    );
    process.exit(1);
  }
  console.log('npm audit gate passed.');
}
