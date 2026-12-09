import { expect, test, type Page } from '@playwright/test';

/**
 * iPhone Duo (Apple's foldable) layout checks: folded and unfolded, both orientations,
 * plus folding and unfolding while a page is open.
 *
 * Apple has not published the screen sizes, so these are CSS-pixel estimates of the
 * Safari viewport (toolbars already taken off the height). Folded is a narrow phone,
 * unfolded is a small landscape tablet that sits between our phone and desktop layouts.
 *
 * The login checks run everywhere. The signed-in checks need the real stack, like
 * learner-journey.spec.ts:
 *   FORGE_E2E_STACK=1 BASE_URL=http://demo.localhost:4200 npx nx e2e learner-e2e
 * Admin, superadmin and storefront are checked too when their dev servers are up
 * (FORGE_E2E_ADMIN_URL, FORGE_E2E_SUPERADMIN_URL, FORGE_E2E_STOREFRONT_URL override the
 * default ports 4201, 4202 and 4203).
 */
const DUO = {
  folded: { width: 466, height: 678 },
  'folded, sideways': { width: 678, height: 466 },
  unfolded: { width: 890, height: 626 },
  'unfolded, upright': { width: 626, height: 890 },
} as const;

const stack = process.env['FORGE_E2E_STACK'] === '1';
const PASSWORD = 'ForgeDemo!2026';

/** Elements that stick out past the right or left edge of the page, outside any scroller. */
async function overflow(
  page: Page,
): Promise<{ scroll: number; width: number; offenders: string[] }> {
  return page.evaluate(() => {
    const width = document.documentElement.clientWidth;
    const offenders: string[] = [];
    for (const el of Array.from(document.querySelectorAll<HTMLElement>('body *'))) {
      const r = el.getBoundingClientRect();
      if (!r.width || !r.height) continue;
      // Fully off the left edge (spam traps, skip links) cannot be scrolled to; ignore it.
      const cut = r.right > width + 1 || (r.left < -1 && r.right > 0);
      if (!cut) continue;
      let scroller = el.parentElement;
      let inside = false;
      while (scroller && scroller !== document.body) {
        const ox = getComputedStyle(scroller).overflowX;
        if (ox === 'auto' || ox === 'scroll' || ox === 'hidden' || ox === 'clip') {
          inside = true;
          break;
        }
        scroller = scroller.parentElement;
      }
      if (inside) continue;
      if (el.closest('.sr-only, .cdk-visually-hidden, [class*="skip"]')) continue;
      offenders.push(`${el.tagName.toLowerCase()}.${el.className}`.slice(0, 80));
    }
    return {
      scroll: document.documentElement.scrollWidth,
      width,
      offenders: offenders.slice(0, 5),
    };
  });
}

async function expectNoSidewaysScroll(page: Page): Promise<void> {
  const o = await overflow(page);
  expect(o.offenders, `sticking out at ${o.width}px`).toEqual([]);
  expect(o.scroll, `page scrolls sideways at ${o.width}px`).toBeLessThanOrEqual(o.width);
}

test.describe('iPhone Duo: learner sign-in page', () => {
  for (const [name, viewport] of Object.entries(DUO)) {
    test(`fits ${name} (${viewport.width}×${viewport.height})`, async ({ page }) => {
      await page.setViewportSize(viewport);
      await page.goto('/login');
      await expect(page.getByRole('button', { name: /sign.?in/i })).toBeVisible();
      await expectNoSidewaysScroll(page);
    });
  }

  test('lets the page use the whole screen, with the safe areas padded', async ({ page }) => {
    await page.goto('/login');
    const meta = await page.locator('meta[name="viewport"]').getAttribute('content');
    expect(meta).toContain('viewport-fit=cover');
  });

  test('keeps fitting while the phone is folded and unfolded', async ({ page }) => {
    await page.setViewportSize(DUO.folded);
    await page.goto('/login');
    for (const viewport of [DUO.unfolded, DUO.folded, DUO['unfolded, upright'], DUO.folded]) {
      await page.setViewportSize(viewport);
      await expect(page.getByRole('button', { name: /sign.?in/i })).toBeInViewport();
      await expectNoSidewaysScroll(page);
    }
  });
});

test.describe('iPhone Duo: signed-in learner', () => {
  test.skip(!stack, 'Set FORGE_E2E_STACK=1 with the API and seed_demo running.');
  test.describe.configure({ mode: 'serial' });

  const pages = ['/', '/courses', '/progress', '/history', '/profile', '/arcade', '/tutor'];

  async function signIn(page: Page): Promise<void> {
    await page.goto('/login');
    await page.getByLabel(/email/i).fill('learner@demo.test');
    await page.getByLabel(/password/i).fill(PASSWORD);
    await page.getByRole('button', { name: /sign.?in/i }).click();
    await page.waitForURL((url) => !url.pathname.startsWith('/login'));
  }

  for (const [name, viewport] of Object.entries(DUO)) {
    test(`every main page fits ${name}`, async ({ page }) => {
      await page.setViewportSize(viewport);
      await signIn(page);
      for (const path of pages) {
        await page.goto(path);
        await page.waitForLoadState('networkidle');
        await expectNoSidewaysScroll(page);
      }
    });
  }

  test('folded shows the bottom tab bar, unfolded shows the side rail, without reloading', async ({
    page,
  }) => {
    await page.setViewportSize(DUO.folded);
    await signIn(page);
    const rail = page.locator('.sf-shell__rail');
    const signOut = page.getByRole('button', { name: 'Sign out' });

    const railBox = async () => (await rail.boundingBox()) ?? { x: 0, y: 0, width: 0, height: 0 };

    // Folded: the rail is a full-width bar along the bottom edge.
    let box = await railBox();
    expect(box.width).toBeGreaterThanOrEqual(DUO.folded.width - 1);
    expect(box.y + box.height).toBeGreaterThanOrEqual(DUO.folded.height - 1);

    // Unfolded: the same page switches to the side rail, and the top bar stays on one line.
    await page.setViewportSize(DUO.unfolded);
    box = await railBox();
    expect(box.x).toBe(0);
    expect(box.width).toBeLessThan(120);
    expect(box.height).toBeGreaterThanOrEqual(DUO.unfolded.height - 1);
    const signOutBox = await signOut.boundingBox();
    expect(signOutBox?.height ?? 0).toBeLessThanOrEqual(40);
    await expect(page.locator('.sf-shell__crumbs')).toBeInViewport();
    await expectNoSidewaysScroll(page);

    // Folding again brings the bottom bar back.
    await page.setViewportSize(DUO.folded);
    box = await railBox();
    expect(box.width).toBeGreaterThanOrEqual(DUO.folded.width - 1);
    await expectNoSidewaysScroll(page);
  });

  test('the Resume button keeps a long lesson title inside the button', async ({ page }) => {
    await page.setViewportSize(DUO.unfolded);
    await signIn(page);
    const resume = page.getByRole('link', { name: /^Resume/ });
    if ((await resume.count()) === 0) return; // no course in progress on this database
    const fits = await resume.first().evaluate((el) => el.scrollHeight <= el.clientHeight + 1);
    expect(fits).toBe(true);
  });
});

const others = [
  {
    app: 'admin',
    base: process.env['FORGE_E2E_ADMIN_URL'] ?? 'http://demo.localhost:4201',
    email: 'admin@demo.test',
    pages: [
      '/',
      '/members',
      '/courses',
      '/reports',
      '/client-report',
      '/training-matrix',
      '/audit',
    ],
  },
  {
    app: 'superadmin',
    base: process.env['FORGE_E2E_SUPERADMIN_URL'] ?? 'http://localhost:4202',
    email: 'root@soteriaforge.test',
    pages: ['/', '/tenants', '/analytics', '/audit', '/access-review'],
  },
  {
    app: 'storefront',
    base: process.env['FORGE_E2E_STOREFRONT_URL'] ?? 'http://localhost:4203',
    email: null,
    pages: ['/', '/catalog', '/contact', '/privacy'],
  },
];

for (const { app, base, email, pages } of others) {
  test.describe(`iPhone Duo: ${app}`, () => {
    test.skip(!stack, 'Set FORGE_E2E_STACK=1 with the API and all app dev servers running.');

    for (const [name, viewport] of Object.entries(DUO)) {
      test(`every main page fits ${name}`, async ({ page }) => {
        await page.setViewportSize(viewport);
        if (email) {
          await page.goto(`${base}/login`);
          await page.getByLabel(/email/i).fill(email);
          await page.getByLabel(/password/i).fill(PASSWORD);
          await page.getByRole('button', { name: /sign.?in/i }).click();
          await page.waitForURL((url) => !url.pathname.startsWith('/login'));
        }
        for (const path of pages) {
          await page.goto(`${base}${path}`);
          await page.waitForLoadState('networkidle');
          await expectNoSidewaysScroll(page);
          if (email) {
            await expect(page.getByRole('button', { name: 'Sign out' })).toBeInViewport();
          }
        }
      });
    }
  });
}
