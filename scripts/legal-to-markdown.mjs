// Writes the storefront legal pages to docs/legal/*.md so counsel can redline them.
// Usage: node scripts/legal-to-markdown.mjs [outDir]   (Node 22.18+ strips the TS types)
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import {
  LEGAL_CONTACT,
  LEGAL_DOCS,
  LEGAL_DRAFT,
  LEGAL_UPDATED,
} from '../apps/storefront/src/app/pages/legal-content.ts';

const out = process.argv[2] ?? 'docs/legal';
mkdirSync(out, { recursive: true });

for (const [key, doc] of Object.entries(LEGAL_DOCS)) {
  const lines = [`# ${doc.title}`, '', `_Last updated ${LEGAL_UPDATED}_`, ''];
  if (LEGAL_DRAFT)
    lines.push('> **DRAFT for counsel review.** Not yet approved; do not rely on it.', '');
  for (const section of doc.sections) {
    lines.push(`## ${section.heading}`, '');
    for (const para of section.body) {
      if (typeof para === 'string') lines.push(para, '');
      else lines.push(...para.map((item) => `- ${item}`), '');
    }
  }
  lines.push(
    '## Contact',
    '',
    `Trainovation Technologies, LLC, Las Vegas, Nevada. ${LEGAL_CONTACT}`,
    '',
  );
  writeFileSync(join(out, `${key}.md`), lines.join('\n'));
  console.log(`wrote ${join(out, `${key}.md`)}`);
}
