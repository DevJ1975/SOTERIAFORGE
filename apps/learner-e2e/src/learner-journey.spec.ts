import { expect, test, type Page } from '@playwright/test';

/**
 * Full-stack learner journey: the real learner app against the real Django API and
 * Postgres, nothing mocked. Opt-in, because it needs the stack running:
 *
 *   # API (DEBUG, demo accounts), on the port the dev build calls
 *   cd backend && DJANGO_DEBUG=true DJANGO_ALLOWED_HOSTS=localhost,.localhost \
 *     uv run python manage.py migrate && uv run python manage.py seed_demo && \
 *     uv run python manage.py runserver 8010
 *   # then, from the repo root
 *   FORGE_E2E_STACK=1 BASE_URL=http://demo.localhost:4200 npx nx e2e learner-e2e
 *
 * `demo.localhost` resolves to this machine in Chromium, and its subdomain picks the
 * `demo` tenant, as `acme.soteriaforge.com` does in production. It completes the first
 * lesson of the demo course, and can be run again on the same database.
 */
const stack = process.env['FORGE_E2E_STACK'] === '1';
const PASSWORD = 'ForgeDemo!2026';

async function signIn(page: Page, email: string, password: string): Promise<void> {
  await page.goto('/login');
  await page.getByLabel(/email/i).fill(email);
  await page.getByLabel(/password/i).fill(password);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
}

test.describe('Learner journey against the real API', () => {
  test.skip(!stack, 'Set FORGE_E2E_STACK=1 with the API and seed_demo running.');
  test.describe.configure({ mode: 'serial' });

  test('a wrong password is refused without saying whether the account exists', async ({
    page,
  }) => {
    await signIn(page, 'learner@demo.test', 'not-the-password');
    await expect(page.getByRole('alert')).toContainText('Invalid email or password');
    await expect(page).toHaveURL(/\/login/);

    await signIn(page, 'nobody@demo.test', 'not-the-password');
    await expect(page.getByRole('alert')).toContainText('Invalid email or password');
  });

  test('a learner signs in, starts a course, finishes a lesson and signs out', async ({ page }) => {
    await signIn(page, 'learner@demo.test', PASSWORD);
    await page.waitForURL((url) => !url.pathname.startsWith('/login'));

    // Home shows real data only: no mock-up schedule or live session.
    await expect(page.getByRole('heading', { level: 1 })).toContainText('Lee');
    await expect(page.getByText('Lab Day')).toHaveCount(0);
    await expect(page.getByText('Crew Alpha')).toHaveCount(0);

    await page.goto('/courses');
    await page.getByRole('link', { name: /(Start|Continue) AI Cyber Defender/ }).click();
    await page.waitForURL(/\/courses\/[0-9a-f-]{36}$/);
    await expect(page.getByRole('heading', { name: 'AI Cyber Defender' })).toBeVisible({
      timeout: 20_000,
    });

    await page.getByText('Why AI assistants are attackable').click();
    await page.waitForURL(/\/lessons\/[0-9a-f-]{36}$/);
    await expect(
      page.getByRole('heading', { name: 'Why AI assistants are attackable' }),
    ).toBeVisible({ timeout: 20_000 });
    const mark = page.getByRole('button', { name: 'Mark as complete' });
    if (await mark.count()) {
      await mark.click();
      await expect(mark).toHaveCount(0, { timeout: 15_000 });
    }

    // The completion is on the server: Home now resumes the course.
    await page.goto('/');
    const resume = page.locator('assurance-home-continue-card');
    await expect(resume).toContainText('AI Cyber Defender', { timeout: 15_000 });
    await expect(resume.getByRole('progressbar')).not.toHaveAttribute('aria-valuenow', '0');

    await page.getByRole('button', { name: /sign out/i }).click();
    await page.waitForURL(/\/login/);
    // Signed out for real: the app can't get back in without a password.
    await page.goto('/courses');
    await page.waitForURL(/\/login/);
  });

  test('staff screens and other tenants stay closed to a learner', async ({ page, request }) => {
    const api = new URL(test.info().project.use.baseURL ?? 'http://demo.localhost:4200');
    api.port = '8010';
    // Node doesn't resolve *.localhost like Chromium; the tenant goes in the header.
    if (api.hostname.endsWith('.localhost')) api.hostname = 'localhost';
    const login = await request.post(`${api.origin}/api/auth/login`, {
      data: { email: 'learner@demo.test', password: PASSWORD, tenant: 'demo' },
      headers: { 'X-Forge-Client': 'web' },
    });
    expect(login.ok()).toBeTruthy();
    const { access } = await login.json();
    const as = (tenant: string) => ({
      Authorization: `Bearer ${access}`,
      'X-Forge-Tenant': tenant,
    });
    expect((await request.get(`${api.origin}/api/members`, { headers: as('demo') })).status()).toBe(
      403,
    );
    expect((await request.get(`${api.origin}/api/quizzes`, { headers: as('demo') })).status()).toBe(
      403,
    );
    expect(
      (await request.get(`${api.origin}/api/courses`, { headers: as('someone-else') })).status(),
    ).toBe(403);
    await page.close();
  });
});
