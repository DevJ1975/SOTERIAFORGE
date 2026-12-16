import { TestBed } from '@angular/core/testing';
import {
  READ_ALOUD_AUDIO_FACTORY,
  ReadAloudService,
  pickVoice,
  speechLang,
} from './read-aloud.service';

interface FakeAudio {
  url: string;
  play: jest.Mock;
  pause: jest.Mock;
  onended: (() => void) | null;
  onerror: (() => void) | null;
}

describe('ReadAloudService', () => {
  let clips: FakeAudio[];
  let spoken: SpeechSynthesisUtterance[];
  let playResult: Promise<void>;

  function setup(): ReadAloudService {
    clips = [];
    spoken = [];
    playResult = Promise.resolve();
    (globalThis as { SpeechSynthesisUtterance?: unknown }).SpeechSynthesisUtterance = class {
      lang = '';
      rate = 1;
      voice: unknown = null;
      onend: (() => void) | null = null;
      onerror: (() => void) | null = null;
      constructor(public text: string) {}
    };
    Object.defineProperty(globalThis, 'speechSynthesis', {
      configurable: true,
      value: {
        speak: jest.fn((u: SpeechSynthesisUtterance) => spoken.push(u)),
        cancel: jest.fn(),
        getVoices: () => [
          { lang: 'en-US', localService: true, name: 'Sam' },
          { lang: 'es-MX', localService: true, name: 'Paulina' },
        ],
      },
    });
    TestBed.configureTestingModule({
      providers: [
        {
          provide: READ_ALOUD_AUDIO_FACTORY,
          useValue: (url: string) => {
            const a: FakeAudio = {
              url,
              play: jest.fn(() => playResult),
              pause: jest.fn(),
              onended: null,
              onerror: null,
            };
            clips.push(a);
            return a as unknown as HTMLAudioElement;
          },
        },
      ],
    });
    return TestBed.inject(ReadAloudService);
  }

  afterEach(() => (document.documentElement.lang = ''));

  it("plays Coach Ray's clip when the content has one", () => {
    const reader = setup();
    reader.read({ key: 'q1', text: 'Which glove?', clipUrl: 'https://x/ray.mp3' });
    expect(clips[0].url).toBe('https://x/ray.mp3');
    expect(spoken).toHaveLength(0);
    expect(reader.playing()).toBe('q1');
    clips[0].onended?.();
    expect(reader.playing()).toBeNull();
  });

  it("reads the words with the device's voice when there is no clip", () => {
    const reader = setup();
    reader.read({ key: 'q1', text: 'Which glove?' });
    expect(spoken[0].text).toBe('Which glove?');
    expect(spoken[0].lang).toBe('en-US');
  });

  it('falls back to the voice when the clip will not play (offline, expired link)', async () => {
    const reader = setup();
    playResult = Promise.reject(new Error('network'));
    reader.read({ key: 'q1', text: 'Which glove?', clipUrl: 'https://x/ray.mp3' });
    await Promise.resolve();
    await Promise.resolve();
    expect(spoken.map((u) => u.text)).toEqual(['Which glove?']);
  });

  it('reads Spanish content in Mexican Spanish, from the page language', () => {
    const reader = setup();
    document.documentElement.lang = 'es';
    reader.read({ key: 'q1', text: '¿Qué guante?' });
    expect(spoken[0].lang).toBe('es-MX');
    expect((spoken[0].voice as { name: string }).name).toBe('Paulina');
  });

  it('a second tap on the same button stops it', () => {
    const reader = setup();
    reader.toggle({ key: 'q1', text: 'One' });
    reader.toggle({ key: 'q1', text: 'One' });
    expect(reader.playing()).toBeNull();
    expect(globalThis.speechSynthesis.cancel).toHaveBeenCalled();
  });

  it('starting another read stops the clip that was playing', () => {
    const reader = setup();
    reader.read({ key: 'q1', text: 'One', clipUrl: 'https://x/1.mp3' });
    reader.read({ key: 'q2', text: 'Two' });
    expect(clips[0].pause).toHaveBeenCalled();
    expect(reader.playing()).toBe('q2');
  });
});

describe('speechLang and pickVoice', () => {
  it('maps bare languages to the variants Forge writes in', () => {
    expect(speechLang('es')).toBe('es-MX');
    expect(speechLang('en')).toBe('en-US');
    expect(speechLang('pt-BR')).toBe('pt-BR');
  });

  it('prefers the exact variant, then any voice of the language', () => {
    const v = (lang: string) => ({ lang, localService: true }) as SpeechSynthesisVoice;
    expect(pickVoice([v('es-ES'), v('es-MX')], 'es-MX')?.lang).toBe('es-MX');
    expect(pickVoice([v('en-US'), v('es-ES')], 'es-MX')?.lang).toBe('es-ES');
    expect(pickVoice([v('en-US')], 'es-MX')).toBeNull();
  });
});
