// Regenerates apps/storefront/public/llms.txt from src/app/core/lms-content.ts.
// Run from the repo root: node --experimental-strip-types apps/storefront/scripts/generate-llms-txt.mjs
import { writeFileSync } from 'node:fs';
import { resolve } from 'node:path';

const SRC = resolve('apps/storefront/src/app/core/lms-content.ts');
const OUT = resolve('apps/storefront/public/llms.txt');
const m = await import(SRC);
const O = 'https://www.soteriaforge.online';
const lines = [
  '# Soteria Forge',
  '',
  `> ${m.LMS_SUMMARY}`,
  '',
  'Soteria Forge is made in Las Vegas, Nevada by Trainovation Technologies, LLC (Trainovations). It is built to SOC 2 controls. Forge Manufacturing is aligned with the OSHA 10 General Industry topics but is not an OSHA Outreach Training Program course and issues no Department of Labor card.',
  '',
  '## Key pages',
  '',
  `- [Home: the safety training LMS](${O}/): product overview, comparison with a general-purpose LMS, buyer FAQ`,
  `- [Book a demo](${O}/demo): 30-minute live demo; a free 90-day trial starts after it, no credit card`,
  `- [Course catalog](${O}/catalog): the safety course library`,
  `- [Help center](${O}/support/help): how-to articles in English and Spanish`,
  `- [Help and FAQ](${O}/support): learner and admin questions`,
  `- [Certificate check](${O}/verify): check a Soteria Forge certificate by its code`,
  `- [Fire extinguisher trainer](https://firetrainer.soteriaforge.online/): the 3D PASS trainer with Coach Ray`,
  `- [One-page overview (PDF)](${O}/assets/site/downloads/Soteria-Forge-One-Pager.pdf)`,
  `- [Business case and ROI worksheet (PDF)](${O}/assets/site/downloads/Soteria-Forge-Business-Case.pdf)`,
  '',
  '## What is included',
  '',
  ...m.LMS_COMPARE.map((r) => `- ${r.need}: ${r.forge}`),
  '',
  '## Frequently asked questions',
  '',
];
for (const f of m.LMS_FAQ) lines.push(`### ${f.q}`, '', f.a, '');
lines.push('## Optional', '', `- [Privacy notice](${O}/privacy)`, `- [Terms](${O}/terms)`, '');
writeFileSync(OUT, lines.join('\n'));
