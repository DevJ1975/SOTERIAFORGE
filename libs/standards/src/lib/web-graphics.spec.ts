import { detectWebGraphics, resetWebGraphicsCheck, WEBGPU_PROBE_MS } from './web-graphics';

describe('detectWebGraphics', () => {
  const nav = navigator as Navigator & { gpu?: unknown };
  let getContext: jest.SpyInstance;

  beforeEach(() => {
    resetWebGraphicsCheck();
    delete nav.gpu;
    getContext = jest.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null);
  });

  afterEach(() => {
    delete nav.gpu;
    getContext.mockRestore();
    jest.useRealTimers();
  });

  it('prefers WebGPU when the browser hands out an adapter', async () => {
    nav.gpu = { requestAdapter: jest.fn().mockResolvedValue({}) };
    await expect(detectWebGraphics()).resolves.toBe('webgpu');
  });

  it('falls back to WebGL 2 when WebGPU has no adapter, and gives the context back', async () => {
    nav.gpu = { requestAdapter: jest.fn().mockResolvedValue(null) };
    const loseContext = jest.fn();
    getContext.mockReturnValue({ getExtension: () => ({ loseContext }) });
    await expect(detectWebGraphics()).resolves.toBe('webgl2');
    expect(getContext).toHaveBeenCalledWith('webgl2');
    expect(loseContext).toHaveBeenCalled();
  });

  it('does not wait forever for a slow WebGPU driver', async () => {
    jest.useFakeTimers();
    nav.gpu = { requestAdapter: () => new Promise(() => undefined) };
    getContext.mockReturnValue({ getExtension: () => null });
    const found = detectWebGraphics();
    await jest.advanceTimersByTimeAsync(WEBGPU_PROBE_MS);
    await expect(found).resolves.toBe('webgl2');
  });

  it('says none when neither works, and checks only once', async () => {
    nav.gpu = { requestAdapter: jest.fn().mockRejectedValue(new Error('blocked')) };
    await expect(detectWebGraphics()).resolves.toBe('none');
    await expect(detectWebGraphics()).resolves.toBe('none');
    expect(getContext).toHaveBeenCalledTimes(1);
  });
});
