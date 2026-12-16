const { record } = require('./rec.cjs');
// Lesson ids are from one local database: look yours up on the course page.
const C = 'http://granite.localhost:4200/courses/75d4ab03-7060-4c98-b0c0-4197e5374bac/lessons/';
const map = {
  Flame: 0,
  'Flame over circle': 0,
  'Exploding bomb': 0,
  'Gas cylinder': 0,
  'Skull and crossbones': 1,
  'Health hazard': 1,
  'Exclamation mark': 1,
  Corrosion: 1,
  Environment: 2,
};
(async () => {
  await record(
    'hz-sort',
    C + 'd4e5b9ac-ef31-4ff0-abc5-84f25e2b24e7',
    { width: 1100, height: 1500 },
    async (p) => {
      await p.evaluate(() => window.scrollTo(0, 250));
      await p.waitForTimeout(1200);
      for (const [label, bi] of Object.entries(map)) {
        const card = p
          .locator('button.sb__card', { hasText: new RegExp('^\\s*' + label + '\\s*$') })
          .first();
        const zone = p.locator('.sb__bucket').nth(bi);
        const a = await card.boundingBox();
        const z = await zone.boundingBox();
        if (!a || !z) {
          console.log('miss', label);
          continue;
        }
        await p.mouse.move(a.x + a.width / 2, a.y + a.height / 2);
        await p.mouse.down();
        await p.mouse.move(a.x + a.width / 2 + 10, a.y + a.height / 2 + 10, { steps: 4 });
        await p.mouse.move(z.x + z.width / 2, z.y + z.height / 2, { steps: 22 });
        await p.mouse.up();
        await p.waitForTimeout(650);
      }
      await p.waitForTimeout(600);
      await p.getByRole('button', { name: 'Check answers' }).click();
      await p.waitForTimeout(3500);
    },
    { sel: 'section.sf-card' },
  );
})();
