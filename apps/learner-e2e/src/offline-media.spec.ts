import { expect, test, type Page } from '@playwright/test';

/**
 * Offline course media, full stack: open the forklift demo course, let the app save it,
 * cut the connection and play a slide lesson from the device (clips, narration and
 * pictures come from `blob:` URLs). Run at iPhone Duo (folded and open) and iPad sizes.
 *
 * Opt-in like learner-journey.spec.ts: the API on :8010 with seed_demo and
 *   seed_forklift_demo --tenant demo --publish   (STANDARDS_LOCAL_ROOT set, DEBUG)
 * then FORGE_E2E_STACK=1 BASE_URL=http://demo.localhost:4200 npx nx e2e learner-e2e.
 */
const stack = process.env['FORGE_E2E_STACK'] === '1';
const PASSWORD = 'ForgeDemo!2026';
const SHOTS = process.env['FORGE_E2E_SHOTS'] ?? '';

const SIZES = [
  { name: 'iphone-duo-folded', width: 466, height: 678 },
  { name: 'iphone-duo-open', width: 626, height: 890 },
  { name: 'ipad', width: 820, height: 1180 },
  { name: 'ipad-landscape', width: 1180, height: 820 },
];

async function signIn(page: Page): Promise<void> {
  await page.goto('/login');
  await page.getByLabel(/email/i).fill('learner@demo.test');
  await page.getByLabel(/password/i).fill(PASSWORD);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await page.waitForURL((url) => !url.pathname.startsWith('/login'));
}

async function shot(page: Page, name: string): Promise<void> {
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/${name}.png` });
}

test.describe('Offline course media', () => {
  test.skip(!stack, 'Set FORGE_E2E_STACK=1 with the API, seed_demo and seed_forklift_demo.');

  for (const size of SIZES) {
    test(`a saved course plays with no connection (${size.name})`, async ({ page, context }) => {
      await page.setViewportSize({ width: size.width, height: size.height });
      await signIn(page);

      // The demo course sits in the Forklift folder, so the Courses page shows the
      // folder card rather than the course; open the folder to reach the course.
      await page.goto('/courses/folders/forklift');
      await page
        .getByRole('link', { name: /Forklift Operator: Demo/ })
        .first()
        .click();
      // A folder link keeps ?folder=forklift so "Back" returns to the folder.
      await page.waitForURL(/\/courses\/[0-9a-f-]{36}(\?folder=[a-z-]+)?$/);
      const status = page.locator('.cd__offline');
      await expect(status).toContainText(/Saved for offline|Ready offline/, { timeout: 60_000 });
      await expect(status).toContainText('on this device');
      // The simulator lessons and the quiz are marked as needing a connection.
      await expect(page.locator('.cd__needs-net').first()).toBeVisible();
      await status.scrollIntoViewIfNeeded();
      await shot(page, `${size.name}-1-course-saved`);

      // The dev server has no service worker, so load the lesson screen's code once while
      // online (the installed app and the web app's service worker already hold it).
      const lessonLink = page.locator('a.cd__lesson', { hasText: 'Moving safely' });
      await lessonLink.click();
      await page.waitForURL(/\/lessons\/[0-9a-f-]{36}$/);
      await page.getByRole('link', { name: 'Back to course' }).click();
      await expect(lessonLink).toBeVisible();

      await context.setOffline(true);
      await lessonLink.click();
      await page.waitForURL(/\/lessons\/[0-9a-f-]{36}$/);

      // Walk the deck until a slide with an uploaded clip shows; it must come from the device.
      // Narration is on every slide: once it plays from the device, the files are in.
      await expect(page.locator('audio')).toHaveAttribute('src', /^blob:/, { timeout: 15_000 });
      const clip = page.getByTestId('slide-clip');
      const next = page.getByRole('button', { name: 'Next' });
      for (let i = 0; i < 8 && !(await clip.count()) && (await next.count()); i++) {
        await next.click();
        await page.waitForTimeout(300);
      }
      await expect(clip).toHaveAttribute('src', /^blob:/);
      await expect
        .poll(() => clip.evaluate((v: HTMLVideoElement) => v.readyState), { timeout: 15_000 })
        .toBeGreaterThanOrEqual(2);
      await expect(page.locator('audio')).toHaveAttribute('src', /^blob:/);
      for (const src of await page
        .locator('img.slide__picture')
        .evaluateAll((imgs) => imgs.map((img) => (img as HTMLImageElement).src))) {
        expect(src).toMatch(/^blob:/);
      }
      await shot(page, `${size.name}-2-offline-clip`);

      await context.setOffline(false);
    });
  }
});
