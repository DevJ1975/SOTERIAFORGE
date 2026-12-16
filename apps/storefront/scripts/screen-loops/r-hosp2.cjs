const { record } = require('./rec.cjs');
// Lesson ids are from one local database: look yours up on the course page.
const C = 'http://granite.localhost:4200/courses/15efa9f0-02f8-48a7-8441-2b8901e23d42/lessons/';
async function smooth(p, dy, ms) {
  await p.evaluate(
    ([dy, ms]) =>
      new Promise((r) => {
        const y0 = scrollY,
          t0 = performance.now();
        function f(t) {
          const k = Math.min(1, (t - t0) / ms);
          const e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
          scrollTo(0, y0 + dy * e);
          if (k < 1) requestAnimationFrame(f);
          else r();
        }
        requestAnimationFrame(f);
      }),
    [dy, ms],
  );
}
(async () => {
  await record(
    'hosp-floor',
    C + '7dd6c531-8418-4217-8df8-f62b5e811a44',
    { width: 1100, height: 1000 },
    async (p) => {
      await p.evaluate(() => window.scrollTo(0, 250));
      await p.waitForTimeout(1500);
      const img = p.locator('section.sf-card img').first();
      const bb = await img.boundingBox();
      const spots = [
        [25, 86, 'Defect'],
        [41, 68, 'Defect'],
        [47, 53, 'OK'],
        [53, 26, 'Defect'],
        [76, 42, 'OK'],
      ];
      for (const [x, y, act] of spots) {
        await p.mouse.click(bb.x + (bb.width * x) / 100, bb.y + (bb.height * y) / 100);
        await p.waitForTimeout(1300);
        await p
          .getByRole('button', { name: new RegExp(act) })
          .first()
          .click()
          .catch((e) => console.log('nobtn', act));
        await p.waitForTimeout(1500);
      }
      await p.waitForTimeout(2500);
    },
  );
  await record(
    'hosp-quiz',
    C + '79e18f4a-9bda-43f5-919f-bdf8a57f8676',
    { width: 1100, height: 1100 },
    async (p) => {
      const q = p.locator('text=refilling a toilet bowl cleaner').first();
      const y = await q.evaluate((e) => e.getBoundingClientRect().top + scrollY - 120);
      await p.evaluate((y) => scrollTo(0, y), y);
      await p.waitForTimeout(2000);
      await p
        .locator('button', { hasText: 'Listen' })
        .nth(0)
        .click()
        .catch(() => undefined); // the button may already be gone; recording carries on
      await p.waitForTimeout(3000);
      await p
        .locator('button', { hasText: /Goggles and gloves, even for a quick refill/ })
        .first()
        .click();
      await p.waitForTimeout(1500);
      await smooth(p, 560, 1600);
      await p.waitForTimeout(1500);
      await p
        .locator('button', { hasText: /Put on goggles and gloves first/ })
        .first()
        .click();
      await p.waitForTimeout(2500);
    },
  );
})();
