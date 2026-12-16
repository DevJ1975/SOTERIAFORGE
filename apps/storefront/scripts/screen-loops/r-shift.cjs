const { record } = require('./rec.cjs');
// Lesson ids are from one local database: look yours up on the course page.
const C = 'http://granite.localhost:4200/courses/75d4ab03-7060-4c98-b0c0-4197e5374bac/lessons/';
(async () => {
  await record(
    'hz-shift',
    C + 'bfd9a3a9-47d3-409c-bebc-af94c07770b7',
    { width: 1100, height: 1300 },
    async (p) => {
      await p.evaluate(() => window.scrollTo(0, 250));
      await p.waitForTimeout(2500);
      await p.getByRole('button', { name: /Read the label first/ }).click();
      await p.waitForTimeout(3500);
      console.log((await p.locator('section.sf-card button').allInnerTexts()).join(' / '));
      const next = p.locator('section.sf-card button', { hasText: /Next|Continue/ }).first();
      if (await next.count()) {
        await next.click();
        await p.waitForTimeout(2500);
      }
      await p
        .getByRole('button', { name: /splash goggles/ })
        .click()
        .catch((e) => console.log('b2 miss'));
      await p.waitForTimeout(3500);
      console.log((await p.locator('section.sf-card button').allInnerTexts()).join(' / '));
    },
    {},
  );
})();
