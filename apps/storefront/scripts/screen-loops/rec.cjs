// Records one learner-app scene. Sign-in comes from FORGE_LEARNER_EMAIL and
// FORGE_LEARNER_PASSWORD (a learner in your local demo company, never a real account).
// Records one learner-app scene and writes the raw video + the card's box for cropping.
const { chromium } = require('playwright');
const fs = require('fs');
async function record(name, url, viewport, act, opts = {}) {
  const b = await chromium.launch();
  // Sign in first in a context that doesn't record, then reuse the storage state.
  const c0 = await b.newContext({ viewport });
  const p0 = await c0.newPage();
  await p0.goto('http://granite.localhost:4200/login');
  await p0.fill('#login-email', opts.email || process.env.FORGE_LEARNER_EMAIL);
  await p0.fill('#login-password', opts.pw || process.env.FORGE_LEARNER_PASSWORD);
  await p0.getByRole('button', { name: 'Sign in', exact: true }).click();
  await p0.waitForTimeout(3500);
  await p0.goto(url);
  await p0.waitForTimeout(4000); // warm caches
  const state = await c0.storageState();
  await c0.close();
  const ctx = await b.newContext({
    viewport,
    storageState: state,
    recordVideo: { dir: (process.env.OUT || 'raw') + '/' + name, size: viewport },
    ...(opts.ctx || {}),
  });
  const p = await ctx.newPage();
  await p.goto(url);
  await p.waitForTimeout(3500);
  await p.addStyleTag({
    content:
      '.otis-fab, [class*="otis"], assurance-otis-launcher, .tour-launcher {display:none !important}' +
      (opts.css || ''),
  });
  const t0 = Date.now();
  let box = null;
  if (opts.sel) box = await p.locator(opts.sel).first().boundingBox();
  await act(p);
  const t1 = Date.now();
  const vpath = await p.video().path();
  await ctx.close();
  await b.close();
  fs.writeFileSync(
    (process.env.OUT || 'raw') + '/' + name + '.json',
    JSON.stringify({ vpath, box, lead: 0 }),
  );
  console.log(name, vpath, box, (t1 - t0) / 1000 + 's');
}
module.exports = { record };
