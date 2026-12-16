import { isPlatformBrowser } from '@angular/common';
import {
  DestroyRef,
  Injectable,
  InjectionToken,
  NgZone,
  PLATFORM_ID,
  inject,
  signal,
} from '@angular/core';

/** Creates the audio element for a recorded clip; overridden in tests. */
export const READ_ALOUD_AUDIO_FACTORY = new InjectionToken<(url: string) => HTMLAudioElement>(
  'READ_ALOUD_AUDIO_FACTORY',
  { providedIn: 'root', factory: () => (url) => new Audio(url) },
);

/** What to read: a recorded clip when the content has one, and the words otherwise. */
export interface ReadAloudRequest {
  /** Identifies what is playing, so its button can show Stop (and a second tap stops it). */
  key: string;
  /** The words. The device's voice reads them when there is no clip, or the clip fails. */
  text: string;
  /** A resolved, playable URL of a recorded Coach Ray clip, if the content has one. */
  clipUrl?: string | null;
  /** The language of `text` ("en", "es", "es-MX"). Defaults to the page's language. */
  lang?: string | null;
}

/**
 * Reads quiz questions and game instructions out loud, for the many Forge learners who
 * read little or not at all.
 *
 * A recorded Coach Ray clip always wins: it is the voice learners know from the lessons,
 * it pronounces the safety words right, and it plays offline once the course is saved
 * on the device. When the content has no clip (most tenant-built quizzes) the device's
 * own speech voice reads the text instead, which works with no connection too.
 *
 * Only one thing plays at a time: starting a read stops the last one. The sound-effects
 * mute switch does not silence this; a learner tapping Listen has asked to hear it.
 */
@Injectable({ providedIn: 'root' })
export class ReadAloudService {
  private readonly isBrowser = isPlatformBrowser(inject(PLATFORM_ID));
  private readonly zone = inject(NgZone);
  private readonly createAudio = inject(READ_ALOUD_AUDIO_FACTORY);
  private audio: HTMLAudioElement | null = null;

  /** The key of what is being read now, or null. */
  private readonly playingKey = signal<string | null>(null);
  readonly playing = this.playingKey.asReadonly();

  /** Whether the device can speak text (clips play regardless). */
  readonly canSpeak = this.isBrowser && typeof globalThis.speechSynthesis?.speak === 'function';

  constructor() {
    inject(DestroyRef).onDestroy(() => this.stop());
  }

  /** Starts reading; a second call with the key that is playing stops it instead. */
  toggle(request: ReadAloudRequest): void {
    if (this.playingKey() === request.key) {
      this.stop();
      return;
    }
    this.read(request);
  }

  read(request: ReadAloudRequest): void {
    if (!this.isBrowser) return;
    this.stop();
    if (request.clipUrl) {
      this.playClip(request);
    } else {
      this.speak(request);
    }
  }

  stop(): void {
    if (this.audio) {
      this.audio.onended = this.audio.onerror = null;
      try {
        this.audio.pause();
      } catch {
        // A clip that never loaded has nothing to pause.
      }
      this.audio = null;
    }
    if (this.canSpeak) globalThis.speechSynthesis.cancel();
    this.playingKey.set(null);
  }

  private playClip(request: ReadAloudRequest): void {
    const audio = this.createAudio(request.clipUrl as string);
    this.audio = audio;
    this.playingKey.set(request.key);
    // A clip that can't load (expired link, offline and not saved) falls back to the
    // device's voice rather than leaving the learner with silence.
    const fallBack = () =>
      this.zone.run(() => {
        if (this.audio !== audio) return;
        this.audio = null;
        this.speak(request);
      });
    audio.onended = () =>
      this.zone.run(() => {
        if (this.audio !== audio) return;
        this.audio = null;
        this.playingKey.set(null);
      });
    audio.onerror = fallBack;
    void Promise.resolve(audio.play()).catch(fallBack);
  }

  private speak(request: ReadAloudRequest): void {
    const text = request.text.trim();
    if (!this.canSpeak || !text) {
      this.playingKey.set(null);
      return;
    }
    const synth = globalThis.speechSynthesis;
    synth.cancel();
    const lang = speechLang(request.lang ?? pageLang());
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = lang;
    // A touch slower than normal: easier to follow for learners reading along, or
    // listening in a second language.
    utterance.rate = 0.9;
    const voice = pickVoice(synth.getVoices?.() ?? [], lang);
    if (voice) utterance.voice = voice;
    const done = () =>
      this.zone.run(() => {
        if (this.playingKey() === request.key) this.playingKey.set(null);
      });
    utterance.onend = done;
    utterance.onerror = done;
    this.playingKey.set(request.key);
    synth.speak(utterance);
  }
}

/** The page's language (`<html lang>`), which the apps keep in step with the learner's. */
function pageLang(): string {
  return (globalThis.document?.documentElement?.lang || 'en').trim();
}

/**
 * The speech language tag for a content language. Spanish is Mexican Spanish, the
 * variant Forge's Spanish courses are written in (Coach Ray es-MX); English is US.
 */
export function speechLang(lang: string): string {
  const tag = lang.trim();
  if (/^es$/i.test(tag)) return 'es-MX';
  if (/^en$/i.test(tag) || !tag) return 'en-US';
  return tag;
}

/**
 * The best installed voice for `lang`: the exact variant, else any voice of the same
 * language (an es-ES voice beats an English one reading Spanish). Null leaves the
 * choice to the device, which picks by `utterance.lang`.
 */
export function pickVoice(
  voices: readonly SpeechSynthesisVoice[],
  lang: string,
): SpeechSynthesisVoice | null {
  const want = lang.toLowerCase().replace('_', '-');
  const base = want.split('-')[0];
  const norm = (v: SpeechSynthesisVoice) => v.lang.toLowerCase().replace('_', '-');
  return (
    voices.find((v) => norm(v) === want && v.localService) ??
    voices.find((v) => norm(v) === want) ??
    voices.find((v) => norm(v).split('-')[0] === base && v.localService) ??
    voices.find((v) => norm(v).split('-')[0] === base) ??
    null
  );
}
