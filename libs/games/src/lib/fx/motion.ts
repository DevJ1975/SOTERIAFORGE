/**
 * Whether the learner asked their device for less motion. Every animation in the
 * games and quizzes checks this: with it on, things still change state (and say so
 * in text), they just don't fly, shake or sparkle.
 */
export function prefersReducedMotion(): boolean {
  return typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/**
 * Counts a number up to `to` over `ms`, easing out so it lands softly, calling `on`
 * each frame. Returns a function that stops it. With reduced motion (or no
 * requestAnimationFrame) it jumps straight to the end.
 */
export function countUp(
  to: number,
  ms: number,
  on: (value: number) => void,
  done?: () => void,
): () => void {
  if (prefersReducedMotion() || typeof requestAnimationFrame !== 'function' || ms <= 0) {
    on(to);
    done?.();
    return () => undefined;
  }
  let raf = 0;
  const start = performance.now();
  const tick = (now: number) => {
    const t = Math.min(1, (now - start) / ms);
    const eased = 1 - Math.pow(1 - t, 3);
    on(Math.round(to * eased));
    if (t < 1) raf = requestAnimationFrame(tick);
    else done?.();
  };
  raf = requestAnimationFrame(tick);
  return () => cancelAnimationFrame(raf);
}
