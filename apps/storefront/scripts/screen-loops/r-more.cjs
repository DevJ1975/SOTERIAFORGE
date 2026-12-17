const { record } = require('./rec.cjs');
// Lesson ids are from one local database: look yours up on the course page.
const C = 'http://granite.localhost:4200/courses/75d4ab03-7060-4c98-b0c0-4197e5374bac/lessons/';
(async () => {
  await record(
    'hz-slides',
    C + '27fdca60-1653-44ff-848c-0d545156056d',
    { width: 1100, height: 1000 },
    async (p) => {
      await p.evaluate(() => window.scrollTo(0, 250));
      await p.waitForTimeout(1500);
      for (let i = 0; i < 4; i++) {
        await p.waitForTimeout(3200);
        await p
          .getByRole('button', { name: /Next/ })
          .first()
          .click()
          .catch(() => undefined); // the button may already be gone; recording carries on
      }
      await p.waitForTimeout(3000);
    },
  );
  await record(
    'hz-quiz',
    C + 'a403dc69-0928-416d-b7ad-d45476a74d08',
    { width: 1100, height: 1300 },
    async (p) => {
      await p.evaluate(() => window.scrollTo(0, 250));
      await p.waitForTimeout(1500);
      const listens = p.locator('section.sf-card button', { hasText: 'Listen' });
      console.log('listen count', await listens.count());
      await listens
        .nth(1)
        .click()
        .catch(() => undefined); // the button may already be gone; recording carries on
      await p.waitForTimeout(2000);
      const opts = p.locator('section.sf-card button', {
        hasText: /Ask for the SDS and a quick briefing/,
      });
      await opts.first().click();
      await p.waitForTimeout(1500);
      await p
        .locator('section.sf-card button', { hasText: /report it so the label is replaced/ })
        .first()
        .click();
      await p.waitForTimeout(1500);
      await p.mouse.wheel(0, 380);
      await p.waitForTimeout(1200);
      await p
        .locator('section.sf-card button', { hasText: /A dust cloud that can explode/ })
        .first()
        .click();
      await p.waitForTimeout(1500);
      await p
        .locator('section.sf-card button', { hasText: /In its labeled spot/ })
        .first()
        .click()
        .catch(() => undefined); // the button may already be gone; recording carries on
      await p.waitForTimeout(2000);
      const html = await p.locator('section.sf-card').innerText();
      console.log(html.slice(0, 600));
    },
  );
})();
