const { record } = require('./rec.cjs');
// Lesson ids are from one local database: look yours up on the course page.
const C = 'http://granite.localhost:4200/courses/15efa9f0-02f8-48a7-8441-2b8901e23d42/lessons/';
(async () => {
  await record(
    'hosp-sort',
    C + 'cf8bf097-3a67-4a99-b875-877e79972923',
    { width: 1100, height: 1300 },
    async (p) => {
      await p.evaluate(() => window.scrollTo(0, 250));
      await p.waitForTimeout(1500);
      const m = {
        'Glass cleaner with ammonia': 1,
        'Plain water rinse': 0,
        'Toilet bowl cleaner (acid)': 1,
        'A dry towel': 0,
        'Vinegar descaler': 1,
        'Lime and rust remover': 1,
      };
      for (const [label, bi] of Object.entries(m)) {
        const card = p.locator('button.sb__card', { hasText: label }).first();
        const zone = p.locator('.sb__bucket').nth(bi);
        const a = await card.boundingBox();
        const z = await zone.boundingBox();
        if (!a || !z) {
          console.log('miss', label);
          continue;
        }
        await p.mouse.move(a.x + a.width / 2, a.y + a.height / 2);
        await p.mouse.down();
        await p.mouse.move(a.x + a.width / 2 + 8, a.y + a.height / 2 + 8, { steps: 4 });
        await p.mouse.move(z.x + z.width / 2, z.y + Math.min(z.height / 2, 80), { steps: 22 });
        await p.mouse.up();
        await p.waitForTimeout(700);
      }
      await p.waitForTimeout(500);
      await p.getByRole('button', { name: 'Check answers' }).click();
      await p.waitForTimeout(4000);
    },
  );
  await record(
    'hosp-floor',
    C + '7dd6c531-8418-4217-8df8-f62b5e811a44',
    { width: 1100, height: 1000 },
    async (p) => {
      await p.evaluate(() => window.scrollTo(0, 250));
      await p.waitForTimeout(1500);
      const img = p.locator('section.sf-card img').first();
      const bb = await img.boundingBox();
      console.log(bb);
      const spots = [
        [25, 86, 'Fix'],
        [41, 68, 'Fix'],
        [47, 53, 'fine'],
        [53, 26, 'Fix'],
      ];
      for (const [x, y, act] of spots) {
        await p.mouse.click(bb.x + (bb.width * x) / 100, bb.y + (bb.height * y) / 100);
        await p.waitForTimeout(900);
        await p
          .getByRole('button', { name: act === 'Fix' ? 'Fix or report' : "It's fine" })
          .click()
          .catch((e) => console.log('nobtn'));
        await p.waitForTimeout(1600);
      }
      await p.waitForTimeout(1500);
    },
  );
  await record(
    'hosp-quiz',
    C + '79e18f4a-9bda-43f5-919f-bdf8a57f8676',
    { width: 1100, height: 1100 },
    async (p) => {
      const q = p.locator('text=refilling a toilet bowl cleaner').first();
      await q.scrollIntoViewIfNeeded();
      await p.evaluate(() => window.scrollBy(0, -90));
      await p.waitForTimeout(1500);
      await p
        .locator('button', { hasText: 'Listen' })
        .nth(1)
        .click()
        .catch(() => undefined); // the button may already be gone; recording carries on
      await p.waitForTimeout(3500);
      await p
        .locator('button', { hasText: /Goggles and gloves, even for a quick refill/ })
        .first()
        .click();
      await p.waitForTimeout(1500);
      for (let i = 0; i < 10; i++) {
        await p.mouse.wheel(0, 45);
        await p.waitForTimeout(80);
      }
      await p.waitForTimeout(2500);
    },
  );
})();
