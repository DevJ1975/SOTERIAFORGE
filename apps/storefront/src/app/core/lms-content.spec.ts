import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { LMS_COMPARE, LMS_FAQ, SCREEN_LOOPS, SCREENSHOTS } from './lms-content';

const PUBLIC = join(__dirname, '../../../public');

describe('LMS content', () => {
  const llms = readFileSync(join(PUBLIC, 'llms.txt'), 'utf8');
  const sitemap = readFileSync(join(PUBLIC, 'sitemap.xml'), 'utf8');
  const allText = [...LMS_FAQ.flatMap((f) => [f.q, f.a]), ...LMS_COMPARE.map((r) => r.forge)].join(
    '\n',
  );

  it('keeps llms.txt in step with the FAQ (rerun scripts/generate-llms-txt.mjs)', () => {
    for (const f of LMS_FAQ) {
      expect(llms).toContain(`### ${f.q}`);
      expect(llms).toContain(f.a);
    }
  });

  it('lists every screenshot and loop in the sitemap, and the files exist', () => {
    for (const s of SCREENSHOTS) {
      expect(sitemap).toContain(s.path);
      expect(() => readFileSync(join(PUBLIC, s.path))).not.toThrow();
    }
    for (const v of SCREEN_LOOPS) {
      expect(sitemap).toContain(`${v.path}.mp4`);
      expect(() => readFileSync(join(PUBLIC, `${v.path}.webp`))).not.toThrow();
    }
  });

  it('follows the claim rules', () => {
    // SOC 2: "built to SOC 2 controls", never certified or compliant.
    expect(allText).not.toMatch(/SOC 2 (certified|compliant|certification)/i);
    expect(allText).toContain('built to SOC 2 controls');
    // No promise of an OSHA Outreach / DOL card.
    expect(allText).not.toMatch(/(earn|get|receive|issues?) (an |your )?OSHA (10|30) card/i);
    // No ratings or reviews.
    expect(allText).not.toMatch(/rating|review(s|ed)? by|stars/i);
  });
});
