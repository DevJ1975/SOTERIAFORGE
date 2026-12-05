import { DestroyRef, Injectable, NgZone, inject, signal } from '@angular/core';

/** The parts of the Web Speech API's SpeechRecognition this service uses. */
interface Recognition {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  maxAlternatives: number;
  onresult: ((event: RecognitionEvent) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}

interface RecognitionEvent {
  resultIndex: number;
  results: ArrayLike<{ isFinal: boolean; 0: { transcript: string } }>;
}

type RecognitionCtor = new () => Recognition;

function recognitionCtor(): RecognitionCtor | null {
  const w = globalThis as unknown as {
    SpeechRecognition?: RecognitionCtor;
    webkitSpeechRecognition?: RecognitionCtor;
  };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

const ERRORS: Record<string, string> = {
  'not-allowed': 'Microphone access is blocked. Allow it in your browser to talk to Otis.',
  'service-not-allowed': 'Microphone access is blocked. Allow it in your browser to talk to Otis.',
  'no-speech': "I didn't hear anything. Tap the mic and try again.",
  'audio-capture': 'No microphone was found.',
  network: 'Voice needs an internet connection. You can still type your question.',
};

/**
 * Talk to Otis: speech to text with the browser's Web Speech API, and answers read
 * aloud with speechSynthesis. Nothing is recorded or sent to Forge; only the final
 * transcript is asked like a typed question. Browsers without speech recognition
 * (e.g. Firefox) get `canListen() === false` and the chat hides the mic.
 *
 * Note: some browsers (Chrome) send the audio to their own speech service to
 * transcribe it; the chat says so next to the mic.
 */
@Injectable()
export class VoiceService {
  private readonly zone = inject(NgZone);
  private recognition: Recognition | null = null;

  readonly canListen = signal(recognitionCtor() !== null);
  readonly canSpeak = signal(typeof globalThis.speechSynthesis?.speak === 'function');

  private readonly _listening = signal(false);
  readonly listening = this._listening.asReadonly();
  private readonly _speaking = signal(false);
  readonly speaking = this._speaking.asReadonly();
  /** What has been heard so far, including words not yet final. */
  private readonly _heard = signal('');
  readonly heard = this._heard.asReadonly();
  private readonly _error = signal<string | null>(null);
  readonly error = this._error.asReadonly();

  constructor() {
    inject(DestroyRef).onDestroy(() => {
      this.stopListening();
      this.stopSpeaking();
    });
  }

  /** Starts listening; calls `onQuestion` once with the final transcript. */
  listen(onQuestion: (text: string) => void, lang = 'en-US'): void {
    const Ctor = recognitionCtor();
    if (!Ctor || this._listening()) return;
    this.stopSpeaking();
    this._error.set(null);
    this._heard.set('');
    const recognition = new Ctor();
    recognition.lang = lang;
    recognition.interimResults = true;
    recognition.continuous = false;
    recognition.maxAlternatives = 1;
    let final = '';
    recognition.onresult = (event) =>
      this.zone.run(() => {
        let interim = '';
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const result = event.results[i];
          if (result.isFinal) final += result[0].transcript;
          else interim += result[0].transcript;
        }
        this._heard.set((final + interim).trim());
      });
    recognition.onerror = (event) =>
      this.zone.run(() => {
        if (event.error !== 'aborted') {
          this._error.set(ERRORS[event.error] ?? 'Voice input stopped. You can type instead.');
        }
      });
    recognition.onend = () =>
      this.zone.run(() => {
        this._listening.set(false);
        this.recognition = null;
        const text = final.trim();
        if (text) onQuestion(text);
      });
    this.recognition = recognition;
    this._listening.set(true);
    try {
      recognition.start();
    } catch {
      this._listening.set(false);
      this.recognition = null;
      this._error.set('Voice input could not start. You can type instead.');
    }
  }

  /** Stops listening; whatever was heard so far is still asked. */
  stopListening(): void {
    this.recognition?.stop();
  }

  speak(text: string, lang = 'en-US'): void {
    const synth = globalThis.speechSynthesis;
    if (!this.canSpeak() || !synth || !text.trim()) return;
    synth.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = lang;
    utterance.rate = 1;
    utterance.onend = () => this.zone.run(() => this._speaking.set(false));
    utterance.onerror = () => this.zone.run(() => this._speaking.set(false));
    this._speaking.set(true);
    synth.speak(utterance);
  }

  stopSpeaking(): void {
    if (this._speaking()) globalThis.speechSynthesis?.cancel();
    this._speaking.set(false);
  }
}
