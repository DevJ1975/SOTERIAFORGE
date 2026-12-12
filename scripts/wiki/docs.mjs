// Writes docs/admin-wiki.md from the wiki content files (libs/tenant/src/lib/*-wiki-content.ts).
// Usage: node scripts/wiki/docs.mjs
import { buildSync } from 'esbuild';
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const out = mkdtempSync(join(tmpdir(), 'wiki-'));
buildSync({
  entryPoints: [
    'libs/tenant/src/lib/admin-wiki-content.ts',
    'libs/tenant/src/lib/console-wiki-content.ts',
  ],
  format: 'cjs',
  outdir: out,
  logLevel: 'error',
});
const require = createRequire(import.meta.url);
const { ADMIN_WIKI } = require(join(out, 'admin-wiki-content.js'));
const { CONSOLE_WIKI } = require(join(out, 'console-wiki-content.js'));

const doc = 'docs/admin-wiki.md';
const marker = '<!-- generated below: node scripts/wiki/docs.mjs -->';
const head = readFileSync(doc, 'utf8').split(marker)[0];
let o = `${head}${marker}\n\n`;
for (const [name, book] of [
  ['Admin app', ADMIN_WIKI],
  ['Superadmin console', CONSOLE_WIKI],
]) {
  const folder = book.assetBase.split('/').pop();
  o += `---\n\n# ${name}: ${book.en.title}\n\n${book.en.intro}\n\n`;
  for (const c of book.categories) {
    const arts = book.articles.filter((a) => a.category === c.key);
    const faqs = book.faqs.filter((f) => f.category === c.key);
    if (!arts.length && !faqs.length) continue;
    o += `## ${c.en}\n\n`;
    for (const a of arts) {
      o += `### ${a.en.title}\n\n_${a.en.summary}_${a.route ? ` Page: \`${a.route}\`.` : ''}\n\n`;
      if (a.status === 'coming')
        o += '> Coming soon: the guide is added when the feature ships.\n\n';
      for (const s of a.en.steps) {
        o += `**${s.title}**\n\n${s.text.join('\n\n')}\n\n`;
        if (s.shot) o += `![${s.alt}](../libs/tenant/src/assets/wiki/${folder}/${s.shot})\n\n`;
      }
      if (a.en.tips?.length) o += a.en.tips.map((t) => `- ${t}`).join('\n') + '\n\n';
    }
    if (faqs.length) {
      o += '#### Questions\n\n';
      for (const f of faqs) o += `**${f.en.q}** ${f.en.a}\n\n`;
    }
  }
}
writeFileSync(doc, o.trimEnd() + '\n');
console.log(`Wrote ${doc}`);
