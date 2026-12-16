import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  PLATFORM_ID,
  computed,
  effect,
  inject,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import { RouterLink } from '@angular/router';
import { firstValueFrom, timeout } from 'rxjs';
import { OtisComponent, type OtisMood, VoiceService } from '@assurance/ai-tutor';
import { STOREFRONT_ENV } from '../../environments/storefront-environment';
import {
  OTIS_CHIPS,
  OTIS_GREETING,
  OTIS_GREETING_AUDIO,
  type OtisAnswer,
  builtInAnswer,
} from '../core/otis-answers';
import { SITE } from '../core/site-content';
import { OtisDock } from './otis-dock.service';

interface ChatLine {
  from: 'otis' | 'you';
  text: string;
  link?: { label: string; path: string; fragment?: string };
}

const SEEN_KEY = 'sf-otis-teaser-seen';
const VOICE_KEY = 'sf-otis-voice';
export const WELCOME_TRANSCRIPT =
  "Hey there, welcome to Soteria Forge! I'm Otis, your safety training sidekick. Look around: forklift simulators, live classes, crew games, and audit-ready reports, all in one place. Got a question? Just ask me. And when you're ready, book a demo and your crew gets ninety days free.";

/** URL of a recorded Otis-voice clip. */
function clip(name: string | undefined): string | undefined {
  return name ? `${SITE}/otis/${name}.mp3` : undefined;
}

function toLink(link: OtisAnswer['link']): ChatLine['link'] {
  if (!link) return undefined;
  const [path, fragment] = link.href.split('#');
  return { label: link.label, path: path || '/', fragment: fragment || undefined };
}

/**
 * Otis, the site's AI guide: a floating launcher, a one-time "say hi" teaser, and a chat
 * panel. He only ever speaks in the Otis voice ("Otis (SoteriaOS)" on ElevenLabs): the
 * welcome, greeting and built-in answers are recorded clips, and live answers from the
 * Forge API (`/api/public/otis`) come back with audio when the server's voice key is set.
 * Built-in answers are used when the API is off or busy. Visitors can mute him.
 * Never plays sound without a click.
 */
@Component({
  selector: 'sf-otis-widget',
  standalone: true,
  imports: [OtisComponent, RouterLink],
  providers: [VoiceService],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (teaser() && !dock.isOpen()) {
      <div class="otis-teaser" role="dialog" aria-label="Otis says hi">
        <button
          type="button"
          class="otis-teaser__close"
          aria-label="Dismiss"
          (click)="dismissTeaser()"
        >
          ×
        </button>
        <p><strong>Hi, I'm Otis!</strong> Want a 15-second welcome tour?</p>
        <div class="otis-teaser__actions">
          <button
            type="button"
            class="site-btn site-btn--ember site-btn--sm"
            (click)="hearWelcome()"
          >
            <span aria-hidden="true">▶</span> Hear Otis
          </button>
          <button
            type="button"
            class="site-btn site-btn--ghost-dark site-btn--sm"
            (click)="openChat()"
          >
            Just chat
          </button>
        </div>
      </div>
    }

    @if (dock.isOpen()) {
      <section
        class="otis-panel"
        role="dialog"
        aria-modal="false"
        aria-labelledby="otis-title"
        (keydown.escape)="close()"
      >
        <header class="otis-panel__head">
          <assurance-otis [mood]="mood()" [size]="52" />
          <div class="otis-panel__title">
            <h2 id="otis-title">Otis</h2>
            <p>AI guide · {{ live() ? 'online' : 'quick answers' }}</p>
          </div>
          <button
            type="button"
            class="otis-icon-btn"
            [attr.aria-pressed]="voiceOn()"
            [attr.aria-label]="voiceOn() ? 'Mute Otis' : 'Unmute Otis'"
            (click)="toggleVoice()"
          >
            <span aria-hidden="true">{{ voiceOn() ? '🔊' : '🔇' }}</span>
          </button>
          <button type="button" class="otis-icon-btn" aria-label="Close chat" (click)="close()">
            <span aria-hidden="true">×</span>
          </button>
        </header>

        <div class="otis-panel__log" #log aria-live="polite">
          @for (line of lines(); track $index) {
            <div class="otis-msg" [class.otis-msg--you]="line.from === 'you'">
              <p>{{ line.text }}</p>
              @if (line.link; as link) {
                <a
                  class="otis-msg__link"
                  [routerLink]="link.path"
                  [fragment]="link.fragment"
                  (click)="onLink()"
                  >{{ link.label }} →</a
                >
              }
            </div>
          }
          @if (thinking()) {
            <div class="otis-msg otis-msg--typing" aria-label="Otis is typing">
              <span></span><span></span><span></span>
            </div>
          }
        </div>

        @if (lines().length < 3) {
          <div class="otis-chips" role="list">
            @for (chip of chips; track chip) {
              <button type="button" role="listitem" class="otis-chip" (click)="ask(chip, true)">
                {{ chip }}
              </button>
            }
          </div>
        }

        <form class="otis-panel__input" (submit)="$event.preventDefault(); send()">
          <label class="visually-hidden" for="otis-q">Ask Otis a question</label>
          <input
            #input
            id="otis-q"
            [value]="draft()"
            (input)="draft.set($any($event.target).value)"
            maxlength="600"
            [placeholder]="voice.listening() ? 'Listening…' : 'Ask about Soteria Forge'"
            autocomplete="off"
          />
          @if (voice.canListen()) {
            <button
              type="button"
              class="otis-icon-btn otis-icon-btn--mic"
              [class.is-on]="voice.listening()"
              [attr.aria-label]="voice.listening() ? 'Stop listening' : 'Ask with your voice'"
              (click)="toggleMic()"
            >
              <span aria-hidden="true">🎙</span>
            </button>
          }
          <button
            type="submit"
            class="site-btn site-btn--ember site-btn--sm"
            [disabled]="!draft().trim()"
          >
            Send
          </button>
        </form>
        <p class="otis-panel__note">
          Otis is an AI assistant and can make mistakes. Don't share personal details.
        </p>
      </section>
    }

    <button
      type="button"
      class="otis-launcher"
      [class.is-open]="dock.isOpen()"
      [attr.aria-label]="dock.isOpen() ? 'Close Otis chat' : 'Chat with Otis, our AI guide'"
      [attr.aria-expanded]="dock.isOpen()"
      (click)="dock.isOpen() ? close() : openChat()"
    >
      <assurance-otis [mood]="dock.isOpen() ? 'happy' : launcherMood()" [size]="56" />
      <span class="otis-launcher__label">Ask Otis</span>
    </button>
  `,
})
export class OtisWidgetComponent {
  protected readonly dock = inject(OtisDock);
  protected readonly voice = inject(VoiceService);
  private readonly http = inject(HttpClient);
  private readonly env = inject(STOREFRONT_ENV);
  private readonly browser = isPlatformBrowser(inject(PLATFORM_ID));

  protected readonly chips = OTIS_CHIPS;
  protected readonly lines = signal<ChatLine[]>([{ from: 'otis', text: OTIS_GREETING }]);
  protected readonly draft = signal('');
  protected readonly thinking = signal(false);
  protected readonly teaser = signal(false);
  protected readonly live = signal(true);
  protected readonly voiceOn = signal(true);
  private readonly playing = signal(false);
  protected readonly launcherMood = signal<OtisMood>('idle');

  protected readonly mood = computed<OtisMood>(() => {
    if (this.voice.listening()) return 'listening';
    if (this.thinking()) return 'scan';
    if (this.playing() || this.voice.speaking()) return 'talking';
    return this.live() ? 'happy' : 'idle';
  });

  private readonly log = viewChild<ElementRef<HTMLElement>>('log');
  private readonly input = viewChild<ElementRef<HTMLInputElement>>('input');
  private audio: HTMLAudioElement | null = null;
  private greeted = false;

  constructor() {
    if (!this.browser) return;
    this.voiceOn.set(this.read(VOICE_KEY) !== 'off');
    // On phones the teaser would cover the hero buttons, so it waits until the visitor
    // has scrolled past the first screen.
    const narrow = window.matchMedia?.('(max-width: 40rem)').matches ?? false;
    const showTeaser = () => {
      if (this.read(SEEN_KEY) || this.teaser()) return;
      if (narrow && window.scrollY < window.innerHeight * 0.8) return;
      this.teaser.set(true);
      window.removeEventListener('scroll', showTeaser);
    };
    const teaserTimer = setTimeout(() => {
      showTeaser();
      if (narrow && !this.teaser())
        window.addEventListener('scroll', showTeaser, { passive: true });
    }, 4000);
    inject(DestroyRef).onDestroy(() => {
      clearTimeout(teaserTimer);
      window.removeEventListener('scroll', showTeaser);
      this.stopAudio();
    });

    // Scroll the log to the newest line.
    effect(() => {
      this.lines();
      this.thinking();
      const el = this.log()?.nativeElement;
      if (el) queueMicrotask(() => (el.scrollTop = el.scrollHeight));
    });

    // "Hear Otis" buttons elsewhere on the page.
    effect(() => {
      if (this.dock.welcomeRequests() > 0) untracked(() => this.playWelcome());
    });

    // Focus the box when the panel opens.
    effect(() => {
      const el = this.input()?.nativeElement;
      if (el && this.dock.isOpen()) queueMicrotask(() => el.focus({ preventScroll: true }));
    });
  }

  protected openChat(): void {
    this.dismissTeaser();
    this.dock.open();
    // The first time the panel opens, Otis says hello (a click, so audio may play).
    if (!this.greeted && this.voiceOn()) this.playClip(clip(OTIS_GREETING_AUDIO));
    this.greeted = true;
  }

  protected hearWelcome(): void {
    this.dismissTeaser();
    this.dock.welcome();
  }

  protected close(): void {
    this.stopAudio();
    this.voice.stopSpeaking();
    this.dock.close();
  }

  protected dismissTeaser(): void {
    this.teaser.set(false);
    this.write(SEEN_KEY, '1');
  }

  protected toggleVoice(): void {
    const on = !this.voiceOn();
    this.voiceOn.set(on);
    this.write(VOICE_KEY, on ? 'on' : 'off');
    if (!on) {
      this.stopAudio();
      this.voice.stopSpeaking();
    }
  }

  protected toggleMic(): void {
    if (this.voice.listening()) {
      this.voice.stopListening();
      return;
    }
    this.stopAudio();
    this.voice.listen((text) => this.ask(text));
  }

  protected onLink(): void {
    // Keep the chat open on desktop; close it on phones so the page is visible.
    if (this.browser && globalThis.matchMedia?.('(max-width: 40rem)').matches) this.close();
  }

  protected send(): void {
    const text = this.draft().trim();
    if (!text) return;
    this.draft.set('');
    this.ask(text);
  }

  /** Ask a question; chips use the built-in answer straight away. */
  async ask(question: string, builtIn = false): Promise<void> {
    if (this.thinking()) return;
    this.stopAudio();
    this.voice.stopSpeaking();
    this.lines.update((l) => [...l, { from: 'you', text: question }]);
    this.thinking.set(true);
    let line: ChatLine;
    let sound: string | undefined;
    const local = builtInAnswer(question);
    if (builtIn || !this.live()) {
      await new Promise((r) => setTimeout(r, 450));
      line = { from: 'otis', text: local.reply, link: toLink(local.link) };
      sound = clip(local.audio);
    } else {
      try {
        const history = this.lines()
          .slice(1)
          .slice(-8)
          .map((l) => ({
            role: l.from === 'you' ? 'user' : 'assistant',
            content: l.text.slice(0, 600),
          }));
        const res = await firstValueFrom(
          this.http
            .post<{ reply: string; audio?: string }>(`${this.env.apiBaseUrl}/api/public/otis`, {
              messages: history,
              voice: this.voiceOn(),
            })
            .pipe(timeout(20000)),
        );
        // Keep the helpful link from the built-in answer when the topics match.
        line = { from: 'otis', text: res.reply, link: toLink(local.link) };
        // Only the server's Otis-voice audio is played, so Otis never speaks in a
        // different (browser) voice.
        sound = res.audio?.startsWith('data:audio/mpeg;base64,') ? res.audio : undefined;
      } catch {
        this.live.set(false);
        line = { from: 'otis', text: local.reply, link: toLink(local.link) };
        sound = clip(local.audio);
      }
    }
    this.thinking.set(false);
    this.lines.update((l) => [...l, line]);
    if (this.voiceOn() && sound) this.playClip(sound);
  }

  private playWelcome(): void {
    if (!this.browser) return;
    this.voice.stopSpeaking();
    this.stopAudio();
    if (!this.lines().some((l) => l.text === WELCOME_TRANSCRIPT)) {
      this.lines.update((l) => [...l, { from: 'otis', text: WELCOME_TRANSCRIPT }]);
    }
    if (!this.voiceOn()) {
      this.voiceOn.set(true);
      this.write(VOICE_KEY, 'on');
    }
    this.playClip(`${SITE}/otis-welcome.mp3`);
  }

  /** Play a clip in the Otis voice, replacing whatever he was saying. */
  private playClip(src: string | undefined): void {
    if (!this.browser || !src) return;
    this.stopAudio();
    const audio = new Audio(src);
    this.audio = audio;
    audio.onended = () => this.playing.set(false);
    audio.onerror = () => this.playing.set(false);
    this.playing.set(true);
    audio.play().catch(() => this.playing.set(false));
  }

  private stopAudio(): void {
    if (this.audio) {
      this.audio.pause();
      this.audio = null;
    }
    this.playing.set(false);
  }

  private read(key: string): string | null {
    try {
      return globalThis.localStorage?.getItem(key) ?? null;
    } catch {
      return null;
    }
  }

  private write(key: string, value: string): void {
    try {
      globalThis.localStorage?.setItem(key, value);
    } catch {
      /* private mode: fine to forget */
    }
  }
}
