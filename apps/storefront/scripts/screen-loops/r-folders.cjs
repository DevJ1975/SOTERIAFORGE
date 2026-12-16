const { record } = require('./rec.cjs');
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
    'folders',
    'http://granite.localhost:4200/courses',
    { width: 1280, height: 860 },
    async (p) => {
      await p.waitForTimeout(3500);
      await smooth(p, 420, 2200);
      await p.waitForTimeout(3500);
      await smooth(p, -420, 2000);
      await p.waitForTimeout(1000);
    },
  );
})();
