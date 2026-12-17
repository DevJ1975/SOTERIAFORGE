/**
 * Can this browser draw a Unity 3D lesson at all?
 *
 * Forge's Unity builds (Unity 6.7 and later) try WebGPU first and fall back to WebGL 2
 * on their own, so the lesson page only needs to know whether at least one of the two
 * works. If neither does, the sim would load 50 MB and then show a blank box, so the
 * page says so up front instead (ManagedCmi5PlayerComponent).
 *
 * The check runs in the lesson page, not inside the sim's frame. That is close enough:
 * it is the same browser on the same graphics card, and WebGPU is not behind an iframe
 * permission in any browser today, so a frame can use whatever the page can.
 */
export type WebGraphics = 'webgpu' | 'webgl2' | 'none';

/** How long to wait for a WebGPU adapter before moving on to the WebGL 2 check. */
export const WEBGPU_PROBE_MS = 1500;

let cached: Promise<WebGraphics> | null = null;

/** The best graphics API this browser offers. Checked once per page load. */
export function detectWebGraphics(): Promise<WebGraphics> {
  cached ??= probe();
  return cached;
}

/** Forget the cached answer (tests only). */
export function resetWebGraphicsCheck(): void {
  cached = null;
}

async function probe(): Promise<WebGraphics> {
  // Server-side rendering or a worker: nothing to check, and never block the lesson.
  if (typeof navigator === 'undefined' || typeof document === 'undefined') return 'webgl2';

  if (await hasWebGpu()) return 'webgpu';
  if (hasWebGl2()) return 'webgl2';
  return 'none';
}

async function hasWebGpu(): Promise<boolean> {
  // navigator.gpu is missing from older browsers' type definitions, hence the cast.
  const gpu = (navigator as Navigator & { gpu?: { requestAdapter(): Promise<unknown> } }).gpu;
  if (!gpu?.requestAdapter) return false;
  try {
    // The API can exist with no usable adapter behind it (blocklisted driver, a VM,
    // Safari before iOS 26 with the flag on). Only a real adapter counts. Some
    // drivers take a while to answer, so give up after a moment rather than hold
    // the lesson page.
    const adapter = await Promise.race([
      gpu.requestAdapter(),
      new Promise<null>((resolve) => setTimeout(() => resolve(null), WEBGPU_PROBE_MS)),
    ]);
    return adapter != null;
  } catch {
    return false;
  }
}

function hasWebGl2(): boolean {
  try {
    const canvas = document.createElement('canvas');
    const gl = canvas.getContext('webgl2');
    if (!gl) return false;
    // Browsers allow only a handful of live GL contexts per page; hand this one back
    // straight away so the sim can have its own.
    gl.getExtension('WEBGL_lose_context')?.loseContext();
    return true;
  } catch {
    return false;
  }
}
