// Takes the wiki screenshots from locally running apps. See docs/admin-wiki.md.
// Usage: OUT=<folder> node scripts/wiki/screenshots.mjs admin|console
import { chromium } from 'playwright';
const OUT = process.env.OUT;
const PW = process.env.WIKI_PASSWORD ?? 'ForgeDemo!2026'; // seed_demo's local password
const ADMIN_EMAIL = process.env.WIKI_ADMIN_EMAIL ?? ADMIN_EMAIL;
const SUPER_EMAIL = process.env.WIKI_SUPERADMIN_EMAIL ?? SUPER_EMAIL;
async function login(p, base, email) {
  await p.goto(base + '/login');
  await p.waitForSelector('#login-email', { timeout: 20000 });
  await p.fill('#login-email', email);
  await p.fill('#login-password', PW);
  await p.keyboard.press('Enter');
  await p.waitForURL((u) => !u.pathname.startsWith('/login'), { timeout: 20000 });
  await p.waitForTimeout(1500);
}
async function settle(p, ms = 1800) {
  await p.waitForLoadState('networkidle').catch(() => undefined);
  await p.waitForTimeout(ms);
}
async function go(p, base, path) {
  await p.goto(base + path);
  await settle(p);
}
async function shot(p, name, opts = {}) {
  await p.screenshot({ path: `${OUT}/${name}`, ...opts });
  console.log('shot', name);
}
async function scrollTo(p, text) {
  const el = p.getByText(text, { exact: false }).first();
  await el.scrollIntoViewIfNeeded();
  await p.evaluate(() => window.scrollBy(0, -90));
  await p.waitForTimeout(400);
}
async function tryStep(name, fn) {
  try {
    await fn();
  } catch (e) {
    console.log('FAIL', name, e.message.split('\n')[0]);
  }
}

(async () => {
  const b = await chromium.launch();
  const which = process.argv[2];
  if (which === 'admin') {
    const A = 'http://granite.localhost:4201';
    const ctx = await b.newContext({
      viewport: { width: 1400, height: 900 },
      deviceScaleFactor: 1,
    });
    const p = await ctx.newPage();
    await login(p, A, ADMIN_EMAIL);
    await tryStep('home', async () => {
      await go(p, A, '/');
      await shot(p, 'home.png');
    });
    await tryStep('members', async () => {
      await go(p, A, '/members');
      await shot(p, 'members.png');
    });
    // Needs someone still "invited" on the first page of the table (invite one first).
    await tryStep('members-resend', async () => {
      await go(p, A, '/members');
      await p.locator('[data-testid="resend-invite"]').first().scrollIntoViewIfNeeded();
      await p.evaluate(() => window.scrollBy(0, 200));
      await p.waitForTimeout(400);
      await shot(p, 'members-resend.png');
    });
    await tryStep('members-actions', async () => {
      await go(p, A, '/members');
      await p.locator('p-table, table').first().scrollIntoViewIfNeeded();
      await p.evaluate(() => window.scrollBy(0, -60));
      await p.waitForTimeout(400);
      await shot(p, 'members-actions.png');
    });
    await tryStep('members-pin', async () => {
      await go(p, A, '/members');
      await p.getByPlaceholder('Full name').fill('Luis Ortega');
      await p.getByRole('button', { name: 'Add worker' }).click();
      await p.getByText('signs in').first().waitFor({ timeout: 10000 });
      await scrollTo(p, 'Add Field Worker');
      await shot(p, 'members-pin.png');
    });
    await tryStep('courses', async () => {
      await go(p, A, '/courses');
      await shot(p, 'courses.png');
    });
    await tryStep('course-editor', async () => {
      await go(p, A, '/courses');
      await p.getByRole('button', { name: 'Edit' }).first().click();
      await settle(p);
      await shot(p, 'course-editor.png');
      await scrollTo(p, 'Assign to Learners');
      await shot(p, 'course-assign.png');
    });
    await tryStep('slide-builder', async () => {
      await go(p, A, '/courses');
      const rows = await p.getByRole('button', { name: 'Edit' }).count();
      for (let i = 0; i < rows; i++) {
        await go(p, A, '/courses');
        await p.getByRole('button', { name: 'Edit' }).nth(i).click();
        await settle(p);
        const link = p.locator('[data-testid=build-slides]').first();
        if (await link.count()) {
          await link.click();
          await settle(p, 3000);
          await shot(p, 'slide-builder.png');
          return;
        }
      }
      console.log('no slides lesson');
    });
    await tryStep('quizzes', async () => {
      await go(p, A, '/quizzes');
      await shot(p, 'quizzes.png');
      await p.getByRole('button', { name: 'Edit' }).first().click();
      await settle(p);
      await shot(p, 'quiz-editor.png');
    });
    await tryStep('games', async () => {
      await go(p, A, '/games');
      await shot(p, 'games.png');
    });
    await tryStep('site-profile', async () => {
      await go(p, A, '/site-profile');
      await shot(p, 'site-profile.png');
    });
    await tryStep('matrix', async () => {
      await go(p, A, '/training-matrix');
      await shot(p, 'matrix.png');
      await p
        .getByRole('tab', { name: 'Employees' })
        .or(p.getByRole('button', { name: 'Employees', exact: true }))
        .first()
        .click();
      await settle(p);
      await p.getByRole('button', { name: 'Edit' }).first().click();
      await settle(p);
      await shot(p, 'matrix-employee.png');
      await go(p, A, '/training-matrix');
      await p
        .getByRole('tab', { name: 'Who is behind' })
        .or(p.getByRole('button', { name: 'Who is behind' }))
        .first()
        .click();
      await settle(p);
      await shot(p, 'matrix-behind.png');
    });
    await tryStep('practical', async () => {
      await go(p, A, '/practical');
      await shot(p, 'practical.png');
    });
    await tryStep('cohorts', async () => {
      await go(p, A, '/cohorts');
      await shot(p, 'cohorts.png');
    });
    await tryStep('badges', async () => {
      await go(p, A, '/badges');
      await shot(p, 'badges.png');
    });
    await tryStep('arcade', async () => {
      await go(p, A, '/arcade');
      await shot(p, 'arcade.png');
    });
    await tryStep('knowledge', async () => {
      await go(p, A, '/knowledge');
      await shot(p, 'knowledge.png');
    });
    await tryStep('coach-review', async () => {
      await go(p, A, '/coach-review');
      await shot(p, 'coach-review.png');
    });
    await tryStep('analytics', async () => {
      await go(p, A, '/analytics');
      await shot(p, 'analytics.png');
    });
    await tryStep('client-report', async () => {
      await go(p, A, '/client-report');
      await p.getByRole('button', { name: 'Run report' }).click();
      await p
        .getByText('Summary')
        .first()
        .waitFor({ timeout: 30000 })
        .catch(() => undefined);
      await settle(p);
      await shot(p, 'client-report.png');
    });
    await tryStep('reports', async () => {
      await go(p, A, '/reports');
      await shot(p, 'reports.png');
    });
    await tryStep('audit', async () => {
      await go(p, A, '/audit');
      await shot(p, 'audit.png');
    });
    await tryStep('scorm', async () => {
      await go(p, A, '/standards');
      await shot(p, 'scorm.png');
    });
    await tryStep('lrs', async () => {
      await go(p, A, '/lrs');
      await shot(p, 'lrs.png');
    });
    await tryStep('branding', async () => {
      await go(p, A, '/branding');
      await shot(p, 'branding.png');
    });
    await tryStep('security', async () => {
      await go(p, A, '/security');
      await shot(p, 'security.png');
    });
    await tryStep('access-review', async () => {
      await go(p, A, '/access-review');
      await shot(p, 'access-review.png');
    });
    await tryStep('support', async () => {
      await go(p, A, '/support');
      await shot(p, 'support.png');
    });
    await tryStep('errors', async () => {
      await go(p, A, '/errors');
      await shot(p, 'errors.png');
    });
    // Wiki itself, for review boards (not used in the guides).
    await tryStep('wiki', async () => {
      await go(p, A, '/wiki');
      await shot(p, '_wiki-home.png');
      await go(p, A, '/wiki/training-matrix');
      await shot(p, '_wiki-article.png', { fullPage: true });
    });
    // Folded iPhone Duo
    const duo = await b.newContext({
      viewport: { width: 466, height: 678 },
      deviceScaleFactor: 2,
      isMobile: true,
      hasTouch: true,
    });
    const d = await duo.newPage();
    await login(d, A, ADMIN_EMAIL);
    await tryStep('duo', async () => {
      await go(d, A, '/');
      await shot(d, 'home-duo-folded.png');
      await go(d, A, '/wiki');
      await shot(d, '_wiki-duo-folded.png');
      await go(d, A, '/wiki/invite-members');
      await shot(d, '_wiki-article-duo-folded.png');
    });
    const open = await b.newContext({
      viewport: { width: 626, height: 890 },
      deviceScaleFactor: 2,
      isMobile: true,
      hasTouch: true,
    });
    const o = await open.newPage();
    await login(o, A, ADMIN_EMAIL);
    await tryStep('duo-open', async () => {
      await go(o, A, '/wiki');
      await shot(o, '_wiki-duo-open.png');
    });
  } else {
    const S = 'http://app.localhost:4202';
    const ctx = await b.newContext({ viewport: { width: 1400, height: 900 } });
    const p = await ctx.newPage();
    await login(p, S, SUPER_EMAIL);
    for (const [path, name] of [
      ['/', 'home.png'],
      ['/tenants', 'tenants.png'],
      ['/library', 'library.png'],
      ['/support', 'support.png'],
      ['/errors', 'errors.png'],
      ['/analytics', 'analytics.png'],
      ['/audit', 'audit.png'],
      ['/access-review', 'access-review.png'],
      ['/security', 'security.png'],
    ]) {
      await tryStep(name, async () => {
        await go(p, S, path);
        await shot(p, name);
      });
    }
    // Email page: setup card (with a test address typed in), then the log.
    await tryStep('email', async () => {
      await go(p, S, '/email');
      await p.fill('input[name="testTo"]', 'jay@example.com');
      await shot(p, 'email-setup.png');
      await scrollTo(p, 'Sent and queued');
      await shot(p, 'email-log.png');
    });
    // Invite people: the Waiting to accept list with each invite email's status.
    await tryStep('invite-email-status', async () => {
      await go(p, S, '/invites?tenant=granite');
      await scrollTo(p, 'Waiting to accept');
      await shot(p, 'invite-email-status.png');
    });
    await tryStep('library-course', async () => {
      await go(p, S, '/library');
      if (await p.getByRole('button', { name: 'Edit' }).count()) return;
      await p.getByPlaceholder('Course title').fill('Hazard Communication (GHS) Essentials');
      await p
        .getByPlaceholder('Description (optional)')
        .fill('Labels, safety data sheets and pictograms for every employee.');
      await p.getByRole('button', { name: 'New Course' }).click();
      await settle(p);
    });
    await tryStep('library-editor', async () => {
      await go(p, S, '/library');
      await p.getByRole('button', { name: 'Edit' }).first().click();
      await settle(p);
      await shot(p, 'library-editor.png');
    });
    await tryStep('library-share', async () => {
      await go(p, S, '/library');
      await p.getByRole('button', { name: 'Share' }).first().click();
      await settle(p, 1200);
      await scrollTo(p, 'Select tenants to share');
      await shot(p, 'library-share.png');
    });
    await tryStep('wiki', async () => {
      await go(p, S, '/wiki');
      await shot(p, '_wiki-home.png');
    });
    const duo = await b.newContext({
      viewport: { width: 466, height: 678 },
      deviceScaleFactor: 2,
      isMobile: true,
      hasTouch: true,
    });
    const d = await duo.newPage();
    await login(d, S, SUPER_EMAIL);
    await tryStep('duo', async () => {
      await go(d, S, '/wiki');
      await shot(d, '_wiki-duo-folded.png');
      await go(d, S, '/wiki/provision-a-tenant');
      await shot(d, '_wiki-article-duo-folded.png');
    });
  }
  await b.close();
})();
