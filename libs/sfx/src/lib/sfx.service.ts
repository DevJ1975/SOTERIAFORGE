import { isPlatformBrowser } from '@angular/common';
import { Injectable, InjectionToken, PLATFORM_ID, inject, signal } from '@angular/core';
import type { SfxId } from './sfx.model';

/** Where the app serves the sounds (see the `assets` globs in the app's project.json). */
export const SFX_BASE_URL = new InjectionToken<string>('SFX_BASE_URL', {
  providedIn: 'root',
  factory: () => 'assets/sfx/',
});

/** Creates the audio element for a sound URL; overridden in tests. */
export const SFX_AUDIO_FACTORY = new InjectionToken<(url: string) => HTMLAudioElement>(
  'SFX_AUDIO_FACTORY',
  { providedIn: 'root', factory: () => (url) => new Audio(url) },
);

/**
 * Makes the Web Audio context the mixer runs on, or null where there is none (the
 * server, jsdom in tests, very old browsers). With null the service falls back to
 * plain audio elements: every sound still plays, just without the mixer's polish.
 */
export const SFX_AUDIO_CONTEXT = new InjectionToken<() => AudioContext | null>(
  'SFX_AUDIO_CONTEXT',
  {
    providedIn: 'root',
    factory: () => () => {
      const Ctor =
        typeof window === 'undefined'
          ? undefined
          : (window.AudioContext ??
            (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext);
      if (!Ctor) return null;
      try {
        return new Ctor({ latencyHint: 'interactive' });
      } catch {
        return null;
      }
    },
  },
);

/** How a single play should sound. All optional; the defaults suit most calls. */
export interface SfxPlayOptions {
  /** 1 is the recorded pitch and speed. 1.12 is about two semitones up. */
  rate?: number;
  /** -1 hard left, 0 centre, 1 hard right. Games pan by where on screen it happened. */
  pan?: number;
  /** 0 to 1, on top of the master level. */
  volume?: number;
  /**
   * Nudges pitch by a random amount up to this share (0.03 = ±3%). Sounds that repeat
   * quickly (picking up and dropping cards) stop sounding like a machine gun.
   */
  vary?: number;
}

const STORAGE_KEY = 'assurance.sfx.muted';
const VOLUME = 0.6;
/** How much of each sound goes to the small-room reverb. Just enough to add air. */
const REVERB_SEND = 0.14;

/**
 * Plays the courseware sound effects. Sound is only ever a supplement to
 * visual/text feedback, never the sole signal, and the learner can mute it.
 *
 * Where the browser has Web Audio, sounds run through a small mixer: a gentle
 * compressor so loud and quiet clips sit together, a short room reverb for air, and
 * per-play pitch, pan and level. That is what makes them sound produced rather than
 * like clips dropped on a page. Without Web Audio it falls back to audio elements.
 *
 * Muted state persists per browser. With no saved choice, sounds start muted
 * for learners who ask for reduced motion, as a conservative default.
 */
@Injectable({ providedIn: 'root' })
export class SfxService {
  private readonly isBrowser = isPlatformBrowser(inject(PLATFORM_ID));
  private readonly baseUrl = inject(SFX_BASE_URL);
  private readonly createAudio = inject(SFX_AUDIO_FACTORY);
  private readonly createContext = inject(SFX_AUDIO_CONTEXT);
  private readonly cache = new Map<SfxId, HTMLAudioElement>();

  /** Web Audio state, built on first use. `false` means we tried and there is none. */
  private mixer: Mixer | null | false = null;
  private readonly buffers = new Map<SfxId, Promise<AudioBuffer | null>>();

  private readonly mutedState = signal(this.initialMuted());
  /** Whether sounds are currently muted. */
  readonly muted = this.mutedState.asReadonly();

  /** Warms the cache so the first play has no network delay. */
  preload(ids: readonly SfxId[]): void {
    if (!this.isBrowser) return;
    const mixer = this.getMixer();
    for (const id of ids) {
      if (mixer) void this.buffer(mixer, id);
      else this.element(id);
    }
  }

  /** Plays a sound. Never throws: autoplay blocks and missing files are ignored. */
  play(id: SfxId, options: SfxPlayOptions = {}): void {
    if (!this.isBrowser || this.mutedState()) return;
    try {
      const mixer = this.getMixer();
      if (mixer) {
        this.playBuffer(mixer, id, options);
        return;
      }
      const audio = this.element(id);
      audio.currentTime = 0;
      audio.volume = VOLUME * clamp(options.volume ?? 1, 0, 1);
      if (options.rate || options.vary) {
        audio.playbackRate = clamp(varyRate(options), 0.5, 2);
      }
      void Promise.resolve(audio.play()).catch(() => undefined);
    } catch {
      // Audio is a nicety; a failure must never break the lesson.
    }
  }

  /**
   * The "right answer" chime, pitched up a little for each right answer in a row, the
   * way premium games reward a streak. Climbs a major scale and stops after an octave
   * so it never gets shrill.
   */
  playStreak(inARow: number, options: Omit<SfxPlayOptions, 'rate'> = {}): void {
    const scale = [0, 2, 4, 5, 7, 9, 11, 12];
    const step = scale[Math.min(Math.max(inARow - 1, 0), scale.length - 1)];
    this.play('correct', { ...options, rate: Math.pow(2, step / 12) });
  }

  /** Converts a screen x position into a gentle stereo pan (never fully one side). */
  panFor(clientX: number): number {
    if (!this.isBrowser || typeof window === 'undefined' || !window.innerWidth) return 0;
    return clamp((clientX / window.innerWidth) * 2 - 1, -1, 1) * 0.6;
  }

  setMuted(muted: boolean): void {
    this.mutedState.set(muted);
    try {
      localStorage.setItem(STORAGE_KEY, muted ? '1' : '0');
    } catch {
      // Storage can be blocked (private mode); the choice then lasts for the session.
    }
    if (!muted) void this.resume();
  }

  toggle(): void {
    this.setMuted(!this.mutedState());
  }

  // ---- Web Audio -----------------------------------------------------------

  private getMixer(): Mixer | null {
    if (this.mixer === false) return null;
    if (this.mixer) return this.mixer;
    const ctx = this.createContext();
    if (!ctx) {
      this.mixer = false;
      return null;
    }
    this.mixer = buildMixer(ctx);
    this.unlockOnFirstGesture(ctx);
    return this.mixer;
  }

  /**
   * Browsers (Safari above all) start an audio context suspended until the learner
   * touches the page. Resuming on the first tap means the very first card pickup is
   * already audible instead of silent.
   */
  private unlockOnFirstGesture(ctx: AudioContext): void {
    if (typeof document === 'undefined') return;
    const unlock = () => {
      void ctx.resume().catch(() => undefined);
      document.removeEventListener('pointerdown', unlock, true);
      document.removeEventListener('keydown', unlock, true);
    };
    document.addEventListener('pointerdown', unlock, true);
    document.addEventListener('keydown', unlock, true);
  }

  private async resume(): Promise<void> {
    const mixer = this.getMixer();
    if (mixer && mixer.ctx.state === 'suspended') {
      await mixer.ctx.resume().catch(() => undefined);
    }
  }

  private buffer(mixer: Mixer, id: SfxId): Promise<AudioBuffer | null> {
    let pending = this.buffers.get(id);
    if (!pending) {
      pending = fetch(`${this.baseUrl}${id}.mp3`)
        .then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(String(r.status)))))
        .then((data) => decode(mixer.ctx, data))
        .catch(() => {
          // Forget the failure so a later play can try again (flaky shop-floor Wi-Fi).
          this.buffers.delete(id);
          return null;
        });
      this.buffers.set(id, pending);
    }
    return pending;
  }

  private playBuffer(mixer: Mixer, id: SfxId, options: SfxPlayOptions): void {
    const { ctx } = mixer;
    if (ctx.state === 'suspended') void ctx.resume().catch(() => undefined);
    // Played the moment the buffer is ready; the first play of an unloaded sound is
    // a few milliseconds late, every later one is instant.
    void this.buffer(mixer, id).then((buffer) => {
      if (!buffer || this.mutedState()) return;
      const source = ctx.createBufferSource();
      source.buffer = buffer;
      source.playbackRate.value = clamp(varyRate(options), 0.5, 2);
      const gain = ctx.createGain();
      gain.gain.value = clamp(options.volume ?? 1, 0, 1);
      let tail: AudioNode = gain;
      if (options.pan && typeof ctx.createStereoPanner === 'function') {
        const pan = ctx.createStereoPanner();
        pan.pan.value = clamp(options.pan, -1, 1);
        gain.connect(pan);
        tail = pan;
      }
      source.connect(gain);
      tail.connect(mixer.dry);
      tail.connect(mixer.send);
      source.start();
    });
  }

  // ---- Audio element fallback ------------------------------------------------

  private element(id: SfxId): HTMLAudioElement {
    let audio = this.cache.get(id);
    if (!audio) {
      audio = this.createAudio(`${this.baseUrl}${id}.mp3`);
      audio.preload = 'auto';
      audio.volume = VOLUME;
      this.cache.set(id, audio);
    }
    return audio;
  }

  private initialMuted(): boolean {
    if (!this.isBrowser) return true;
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved === '1') return true;
      if (saved === '0') return false;
    } catch {
      // fall through to the default
    }
    return (
      typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches
    );
  }
}

interface Mixer {
  ctx: AudioContext;
  /** Straight to the master bus. */
  dry: AudioNode;
  /** Into the room reverb. */
  send: AudioNode;
}

/**
 * The master chain: every sound -> (dry + a little reverb) -> soft compressor ->
 * master level -> speakers. The compressor keeps a loud fanfare and a quiet tick at
 * comfortable, even levels on phone speakers.
 */
function buildMixer(ctx: AudioContext): Mixer {
  const master = ctx.createGain();
  master.gain.value = VOLUME;
  const comp = ctx.createDynamicsCompressor();
  comp.threshold.value = -18;
  comp.knee.value = 12;
  comp.ratio.value = 3;
  comp.attack.value = 0.004;
  comp.release.value = 0.18;
  comp.connect(master);
  master.connect(ctx.destination);

  const dry = ctx.createGain();
  dry.connect(comp);

  const send = ctx.createGain();
  send.gain.value = REVERB_SEND;
  try {
    const reverb = ctx.createConvolver();
    reverb.buffer = roomImpulse(ctx, 0.9);
    // Darken the reverb so it adds warmth, not hiss.
    const tone = ctx.createBiquadFilter();
    tone.type = 'lowpass';
    tone.frequency.value = 5200;
    send.connect(reverb);
    reverb.connect(tone);
    tone.connect(comp);
  } catch {
    // No convolver: skip the reverb, the dry path still plays.
  }
  return { ctx, dry, send };
}

/**
 * A small-room impulse response made from decaying stereo noise, so no extra file
 * has to be downloaded. Short (under a second) so feedback stays snappy.
 */
function roomImpulse(ctx: AudioContext, seconds: number): AudioBuffer {
  const rate = ctx.sampleRate;
  const length = Math.max(1, Math.floor(rate * seconds));
  const impulse = ctx.createBuffer(2, length, rate);
  for (let ch = 0; ch < 2; ch++) {
    const data = impulse.getChannelData(ch);
    for (let i = 0; i < length; i++) {
      const t = i / length;
      // Quick early reflections, then an exponential tail.
      data[i] = (Math.random() * 2 - 1) * Math.pow(1 - t, 3.2) * (i < rate * 0.004 ? 0.4 : 1);
    }
  }
  return impulse;
}

/** decodeAudioData, in both the promise form and Safari's older callback form. */
function decode(ctx: AudioContext, data: ArrayBuffer): Promise<AudioBuffer> {
  return new Promise((resolve, reject) => {
    const maybe = ctx.decodeAudioData(data, resolve, reject) as Promise<AudioBuffer> | undefined;
    if (maybe && typeof maybe.then === 'function') maybe.then(resolve, reject);
  });
}

function varyRate(options: SfxPlayOptions): number {
  const base = options.rate ?? 1;
  const vary = options.vary ?? 0;
  return vary ? base * (1 + (Math.random() * 2 - 1) * vary) : base;
}

function clamp(n: number, lo: number, hi: number): number {
  return Math.min(hi, Math.max(lo, n));
}
