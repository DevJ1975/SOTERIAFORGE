import { DOCUMENT } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  Injectable,
  computed,
  effect,
  inject,
  input,
  signal,
  viewChild,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { ReadAloudButtonComponent } from '@assurance/sfx';
import { adminErrorMessage } from './admin-api';
import { collectReportContext, describeSpot } from './report-context';
import {
  type ProblemContext,
  type ProblemReason,
  SupportService,
  type SupportTicket,
} from './support-api';

/**
 * Lets any page open the Report a problem sheet, e.g. the "Something wrong here?"
 * link under a lesson. The sheet itself lives once in the app shell.
 */
@Injectable({ providedIn: 'root' })
export class ReportProblemService {
  private readonly asks = signal(0);
  /** Bumps each time someone asks for the sheet; the shell's sheet opens on change. */
  readonly openRequests = this.asks.asReadonly();

  open(): void {
    this.asks.update((n) => n + 1);
  }
}

interface ReasonTile {
  value: ProblemReason;
  en: string;
  es: string;
  /** SVG path data, drawn 24x24 in currentColor. */
  icon: string;
}

/*
 * Six picture buttons, not a dropdown: a lot of Forge learners read little, wear
 * gloves, or are on a phone at the line. Each tile is a picture first and two or three
 * words second, and the sheet's own instructions can be read aloud.
 */
const REASONS: readonly ReasonTile[] = [
  {
    value: 'wrong_answer',
    en: 'The answer is wrong',
    es: 'La respuesta está mal',
    // A check mark with a cross through it.
    icon: 'M4 12.5l4.5 4.5L20 5.5M14 14l6 6m0-6l-6 6',
  },
  {
    value: 'words',
    en: 'Words are wrong',
    es: 'Las palabras están mal',
    // "Aa" with a line under it.
    icon: 'M3 17L7.5 6 12 17M4.6 13h5.8M17.5 10.5a2.8 2.8 0 100 5.6 2.8 2.8 0 000-5.6zm2.8-.5v6.6M3 20.5h18',
  },
  {
    value: 'media',
    en: "Video or sound won't play",
    es: 'El video o el sonido no funciona',
    // A speaker with a slash.
    icon: 'M4 9.5v5h3.5l4.5 4v-13l-4.5 4H4zM15.5 8.5l5 7m0-7l-5 7',
  },
  {
    value: 'stuck',
    en: "Stuck, can't go on",
    es: 'Atorado, no puedo seguir',
    // A hand held up: stop.
    icon: 'M8 13V5.5a1.5 1.5 0 013 0V11m0-6.5a1.5 1.5 0 013 0V11m0-5a1.5 1.5 0 013 0v7.5a7 7 0 01-7 7h-.5A6.5 6.5 0 014 14l-1-2.5a1.5 1.5 0 012.6-1.5L8 13',
  },
  {
    value: 'broken',
    en: 'The page looks broken',
    es: 'La página se ve mal',
    // A window split by a crack.
    icon: 'M3.5 5h17v14h-17zM3.5 9h17M12 9l-2 4 3 2-2 4',
  },
  {
    value: 'other',
    en: 'Something else',
    es: 'Otra cosa',
    // Three dots in a speech bubble.
    icon: 'M4 5h16v11H9l-5 4zM8.5 10.5h.01M12 10.5h.01M15.5 10.5h.01',
  },
];

const WORDS = {
  en: {
    button: 'Report a problem',
    short: 'Report',
    title: 'Report a problem',
    lede: 'Tap the picture that fits. We send the page you are on, so you do not have to explain where.',
    spot: 'Page',
    note: 'Tell us more (you can skip this)',
    notePlaceholder: 'For example: the video stops after 10 seconds',
    blocking: 'It stops my work or my training',
    send: 'Send report',
    sending: 'Sending…',
    cancel: 'Cancel',
    close: 'Close',
    thanks: 'Thank you! We got it.',
    thanksBody: 'Your report number is',
    thanksAfter: 'We will answer on it. You can find it under Support.',
    open: 'See my report',
    pick: 'Tap a picture first.',
    failed: "Couldn't send your report. Try again.",
  },
  es: {
    button: 'Reportar un problema',
    short: 'Reportar',
    title: 'Reportar un problema',
    lede: 'Toque la imagen que corresponde. Enviamos la página donde está, así no tiene que explicar dónde.',
    spot: 'Página',
    note: 'Cuéntenos más (puede saltar esto)',
    notePlaceholder: 'Por ejemplo: el video se detiene a los 10 segundos',
    blocking: 'Me impide trabajar o hacer mi capacitación',
    send: 'Enviar reporte',
    sending: 'Enviando…',
    cancel: 'Cancelar',
    close: 'Cerrar',
    thanks: '¡Gracias! Lo recibimos.',
    thanksBody: 'Su número de reporte es',
    thanksAfter: 'Le responderemos ahí. Lo encuentra en Soporte.',
    open: 'Ver mi reporte',
    pick: 'Primero toque una imagen.',
    failed: 'No se pudo enviar su reporte. Intente de nuevo.',
  },
} as const;

/**
 * The "Report a problem" flag in the app's top bar, and the sheet it opens.
 *
 * A report is a support ticket (category "problem") that already knows where the
 * learner was: page, course, lesson, slide or question, game, screen size and
 * language (see report-context.ts). The support desk is emailed the moment it's sent,
 * with a link straight back to that spot.
 */
@Component({
  selector: 'sf-report-problem',
  standalone: true,
  imports: [RouterLink, ReadAloudButtonComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  // Escape closes the sheet wherever focus is (after sending, the Send button is gone).
  host: { '(document:keydown.escape)': 'isOpen() && close()' },
  template: `
    <button
      #opener
      type="button"
      class="rp-flag"
      [attr.aria-label]="w().button"
      [attr.title]="w().button"
      (click)="show()"
    >
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path
          d="M5 21V4m0 0h11l-2 4 2 4H5"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
      </svg>
      <span class="rp-flag__word">{{ w().short }}</span>
    </button>

    @if (isOpen()) {
      <div #layer class="rp-layer">
        <div class="rp-backdrop" (click)="close()"></div>
        <div
          #sheet
          class="rp-sheet"
          role="dialog"
          aria-modal="true"
          aria-labelledby="rp-title"
          [attr.lang]="lang()"
          tabindex="-1"
        >
          @if (sent(); as t) {
            <div class="rp-done" role="status">
              <svg class="rp-done__check" viewBox="0 0 24 24" aria-hidden="true">
                <circle cx="12" cy="12" r="10" fill="currentColor" />
                <path
                  d="M7 12.5l3.2 3.2L17 9"
                  fill="none"
                  stroke="#fff"
                  stroke-width="2.4"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                />
              </svg>
              <h2 id="rp-title">{{ w().thanks }}</h2>
              <p>
                {{ w().thanksBody }} <strong class="rp-number">{{ t.number }}</strong
                >. {{ w().thanksAfter }}
              </p>
              <div class="rp-actions">
                <a
                  class="sf-btn sf-btn--ghost"
                  [routerLink]="['/support', t.number]"
                  (click)="close()"
                  >{{ w().open }}</a
                >
                <button type="button" class="sf-btn sf-btn--primary" (click)="close()">
                  {{ w().close }}
                </button>
              </div>
            </div>
          } @else {
            <div class="rp-head">
              <h2 id="rp-title">{{ w().title }}</h2>
              <assurance-read-aloud
                [text]="w().title + '. ' + w().lede"
                [lang]="lang()"
                [what]="w().title"
              />
            </div>
            <p class="rp-lede">{{ w().lede }}</p>
            @if (spot()) {
              <p class="rp-spot">
                <span>{{ w().spot }}:</span> {{ spot() }}
              </p>
            }

            <div class="rp-tiles" role="radiogroup" [attr.aria-label]="w().title">
              @for (r of reasons; track r.value) {
                <button
                  type="button"
                  role="radio"
                  class="rp-tile"
                  [class.rp-tile--on]="reason() === r.value"
                  [attr.aria-checked]="reason() === r.value"
                  (click)="reason.set(r.value)"
                >
                  <svg viewBox="0 0 24 24" aria-hidden="true">
                    <path
                      [attr.d]="r.icon"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="1.8"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    />
                  </svg>
                  <span>{{ lang() === 'es' ? r.es : r.en }}</span>
                </button>
              }
            </div>

            <label class="rp-label" for="rp-note">{{ w().note }}</label>
            <textarea
              id="rp-note"
              rows="3"
              maxlength="2000"
              [placeholder]="w().notePlaceholder"
              [value]="note()"
              (input)="note.set($any($event.target).value)"
            ></textarea>

            <label class="rp-check">
              <input
                type="checkbox"
                [checked]="blocking()"
                (change)="blocking.set($any($event.target).checked)"
              />
              {{ w().blocking }}
            </label>

            @if (error()) {
              <p class="rp-error" role="alert">{{ error() }}</p>
            }
            <div class="rp-actions">
              <button type="button" class="sf-btn sf-btn--ghost" (click)="close()">
                {{ w().cancel }}
              </button>
              <button
                type="button"
                class="sf-btn sf-btn--primary"
                [disabled]="busy()"
                (click)="send()"
              >
                {{ busy() ? w().sending : w().send }}
              </button>
            </div>
          }
        </div>
      </div>
    }
  `,
  styles: [
    `
      :host {
        display: inline-flex;
      }
      .rp-flag {
        display: inline-flex;
        align-items: center;
        gap: 0.35rem;
        min-width: 2.75rem;
        min-height: 2.75rem;
        padding: 0 0.6rem;
        border: 1.5px solid currentColor;
        border-radius: 999px;
        background: transparent;
        color: inherit;
        font: inherit;
        font-weight: 600;
        cursor: pointer;
      }
      .rp-flag svg {
        width: 1.35rem;
        height: 1.35rem;
        flex: none;
      }
      .rp-flag:focus-visible {
        outline: 3px solid rgba(220, 72, 27, 0.45);
        outline-offset: 2px;
      }
      /* On narrow phones (the folded iPhone Duo) the flag alone is enough. */
      @media (max-width: 420px) {
        .rp-flag__word {
          position: absolute;
          width: 1px;
          height: 1px;
          overflow: hidden;
          clip: rect(0 0 0 0);
        }
      }
      .rp-layer {
        position: fixed;
        inset: 0;
        z-index: 10000;
      }
      .rp-backdrop {
        position: fixed;
        inset: 0;
        z-index: 1000;
        background: rgba(15, 18, 24, 0.55);
      }
      .rp-sheet {
        position: fixed;
        z-index: 1001;
        left: 50%;
        top: 50%;
        transform: translate(-50%, -50%);
        width: min(36rem, calc(100vw - 1.5rem));
        max-height: calc(100dvh - 1.5rem);
        overflow: auto;
        box-sizing: border-box;
        padding: 1.25rem;
        border-radius: 16px;
        background: var(--sf-surface, #fff);
        color: var(--sf-ink, #1a1d24);
        box-shadow: 0 20px 60px rgba(0, 0, 0, 0.35);
        text-align: left;
        /* The sheet sits inside the top bar, which keeps its items on one line. */
        white-space: normal;
        font-size: 1rem;
      }
      .rp-sheet:focus {
        outline: none;
      }
      .rp-head {
        display: flex;
        gap: 0.75rem;
        align-items: center;
        justify-content: space-between;
      }
      .rp-head h2,
      .rp-done h2 {
        margin: 0;
        font-size: 1.35rem;
      }
      .rp-lede {
        margin: 0.5rem 0;
        color: var(--sf-ink-2, #4a5160);
      }
      .rp-spot {
        margin: 0 0 0.75rem;
        padding: 0.5rem 0.75rem;
        border-radius: 8px;
        background: var(--sf-surface-2, #f3f4f6);
        font-size: 0.9rem;
        overflow-wrap: anywhere;
      }
      .rp-spot span {
        font-weight: 600;
      }
      .rp-tiles {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(9.5rem, 1fr));
        gap: 0.6rem;
      }
      .rp-tile {
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        gap: 0.4rem;
        min-height: 6.25rem;
        padding: 0.6rem;
        border: 2px solid var(--sf-line, #d5d9e0);
        border-radius: 12px;
        background: var(--sf-surface, #fff);
        color: var(--sf-ink, #1a1d24);
        font: inherit;
        font-weight: 600;
        text-align: center;
        cursor: pointer;
      }
      .rp-tile svg {
        width: 2.5rem;
        height: 2.5rem;
        color: var(--sf-ember, #dc481b);
      }
      .rp-tile--on {
        border-color: var(--sf-ember, #dc481b);
        background: rgba(220, 72, 27, 0.08);
        box-shadow: 0 0 0 2px var(--sf-ember, #dc481b);
      }
      .rp-tile:focus-visible {
        outline: 3px solid rgba(220, 72, 27, 0.45);
        outline-offset: 2px;
      }
      .rp-label {
        display: block;
        margin-top: 0.9rem;
        font-weight: 600;
      }
      .rp-sheet textarea {
        width: 100%;
        box-sizing: border-box;
        margin-top: 0.35rem;
        padding: 0.6rem 0.75rem;
        border: 1.5px solid var(--sf-line, #d5d9e0);
        border-radius: 10px;
        font: inherit;
        font-size: 16px;
      }
      .rp-check {
        display: flex;
        gap: 0.6rem;
        align-items: center;
        min-height: 44px;
        margin-top: 0.4rem;
      }
      .rp-check input {
        width: 22px;
        height: 22px;
      }
      .rp-error {
        color: var(--sf-danger, #b42318);
      }
      .rp-actions {
        display: flex;
        flex-wrap: wrap;
        gap: 0.6rem;
        justify-content: flex-end;
        margin-top: 0.9rem;
      }
      .rp-actions .sf-btn {
        min-height: 48px;
      }
      .rp-done {
        text-align: center;
      }
      .rp-done__check {
        width: 3.5rem;
        height: 3.5rem;
        color: var(--sf-success, #1f8a4c);
      }
      .rp-number {
        font-size: 1.1rem;
        letter-spacing: 0.02em;
      }
    `,
  ],
})
export class ReportProblemComponent {
  private readonly api = inject(SupportService);
  private readonly doc = inject(DOCUMENT);
  private readonly requests = inject(ReportProblemService);

  /** Which app is reporting: the server builds the "go to the spot" link from it. */
  readonly app = input<ProblemContext['app']>('learner');
  /** The web build's version, when the app knows it. */
  readonly appVersion = input<string | undefined>(undefined);

  protected readonly reasons = REASONS;
  protected readonly isOpen = signal(false);
  protected readonly reason = signal<ProblemReason | null>(null);
  protected readonly note = signal('');
  protected readonly blocking = signal(false);
  protected readonly busy = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly sent = signal<SupportTicket | null>(null);
  private readonly context = signal<ProblemContext | null>(null);

  /** Follows the page's language (the learner's choice), like the Listen button. */
  protected readonly lang = signal<'en' | 'es'>('en');
  protected readonly w = computed(() => WORDS[this.lang()]);
  protected readonly spot = computed(() => {
    const c = this.context();
    return c ? describeSpot(c, this.lang() === 'es') : '';
  });

  private readonly opener = viewChild<ElementRef<HTMLButtonElement>>('opener');
  private readonly sheet = viewChild<ElementRef<HTMLElement>>('sheet');
  private readonly layer = viewChild<ElementRef<HTMLElement>>('layer');
  private seenRequests = 0;

  constructor() {
    this.lang.set(this.pageLang());
    effect(() => {
      const n = this.requests.openRequests();
      if (n > this.seenRequests) {
        this.seenRequests = n;
        this.show();
      }
    });
    // The flag lives in the top bar, whose stacking keeps anything inside it under the
    // phone's bottom tabs and Ask Otis. Lift the open sheet to <body> so it covers them.
    effect(() => {
      const el = this.layer()?.nativeElement;
      if (el && el.parentElement !== this.doc.body) this.doc.body.appendChild(el);
    });
    // Move focus into the sheet when it opens, so keyboard and screen-reader users
    // land on it rather than behind it.
    effect(() => {
      const el = this.sheet()?.nativeElement;
      if (el) queueMicrotask(() => el.focus());
    });
  }

  /** Opens the sheet, taking a fresh snapshot of where the learner is right now. */
  show(): void {
    this.lang.set(this.pageLang());
    const win = this.doc.defaultView;
    this.context.set(
      win ? collectReportContext(this.app(), this.doc, win, this.appVersion()) : null,
    );
    this.reason.set(null);
    this.note.set('');
    this.blocking.set(false);
    this.error.set(null);
    this.sent.set(null);
    this.isOpen.set(true);
  }

  close(): void {
    this.isOpen.set(false);
    this.opener()?.nativeElement.focus();
  }

  protected async send(): Promise<void> {
    const reason = this.reason();
    if (!reason) {
      this.error.set(this.w().pick);
      return;
    }
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set(null);
    try {
      const ticket = await this.api.reportProblem({
        reason,
        note: this.note().trim(),
        blocking: this.blocking(),
        context: this.context() ?? { app: this.app() },
      });
      this.sent.set(ticket);
    } catch (err) {
      this.error.set(adminErrorMessage(err, this.w().failed));
    } finally {
      this.busy.set(false);
    }
  }

  private pageLang(): 'en' | 'es' {
    return (this.doc.documentElement.lang || '').toLowerCase().startsWith('es') ? 'es' : 'en';
  }
}
