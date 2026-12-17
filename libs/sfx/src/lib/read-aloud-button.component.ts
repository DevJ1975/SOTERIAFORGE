import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { ReadAloudService } from './read-aloud.service';

let nextKey = 0;

/**
 * The Listen button on a quiz question or a game: plays the recorded Coach Ray clip
 * when there is one, else the device reads `text` aloud. Tapping again stops it.
 *
 * Built for gloved hands and learners who don't read: a big target (48px), a speaker
 * picture that says what it does without words, and the word itself in the content's
 * language ("Listen" / "Escuchar").
 */
@Component({
  selector: 'assurance-read-aloud',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (available()) {
      <button
        type="button"
        class="ra"
        [class.ra--on]="on()"
        [attr.aria-pressed]="on()"
        [attr.aria-label]="ariaLabel()"
        (click)="toggle()"
      >
        <svg class="ra__icon" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M4 9v6h4l5 4V5L8 9H4z" fill="currentColor" />
          @if (on()) {
            <rect x="16" y="8" width="2.5" height="8" rx="1" fill="currentColor" />
            <rect x="20" y="8" width="2.5" height="8" rx="1" fill="currentColor" />
          } @else {
            <path
              d="M16 8.5a5 5 0 0 1 0 7M18.5 6a8.5 8.5 0 0 1 0 12"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
            />
          }
        </svg>
        <span class="ra__word">{{ word() }}</span>
      </button>
    }
  `,
  styles: [
    `
      :host {
        display: inline-flex;
      }
      .ra {
        display: inline-flex;
        align-items: center;
        gap: 0.4rem;
        min-height: 48px;
        min-width: 48px;
        padding: 0 0.9rem;
        border: 2px solid var(--sf-ember, #dc481b);
        border-radius: 999px;
        background: var(--sf-surface, #fff);
        color: var(--sf-ember, #dc481b);
        font: inherit;
        font-weight: 600;
        cursor: pointer;
      }
      .ra--on {
        background: var(--sf-ember, #dc481b);
        color: #fff;
      }
      .ra:focus-visible {
        outline: 3px solid rgba(220, 72, 27, 0.45);
        outline-offset: 2px;
      }
      .ra__icon {
        width: 1.5rem;
        height: 1.5rem;
        flex: none;
      }
    `,
  ],
})
export class ReadAloudButtonComponent {
  private readonly reader = inject(ReadAloudService);
  private readonly key = `ra-${nextKey++}`;

  /** The words to read when there is no clip (or it fails to load). */
  readonly text = input.required<string>();
  /** A resolved URL of a recorded Coach Ray clip, if the content has one. */
  readonly clipUrl = input<string | null | undefined>(null);
  /** The language of the text; defaults to the page's. Spanish shows "Escuchar". */
  readonly lang = input<string | null | undefined>(null);
  /** What is read, for screen readers ("Listen to the question"). */
  readonly what = input<string>('');

  readonly on = computed(() => this.reader.playing() === this.key);
  /** Hidden only when there is nothing it could play. */
  readonly available = computed(() => !!this.clipUrl() || this.reader.canSpeak);
  private readonly spanish = computed(() =>
    /^es\b/i.test(this.lang() || globalThis.document?.documentElement?.lang || ''),
  );
  readonly word = computed(() =>
    this.spanish() ? (this.on() ? 'Detener' : 'Escuchar') : this.on() ? 'Stop' : 'Listen',
  );
  readonly ariaLabel = computed(() => {
    const what = this.what();
    if (!what) return this.word();
    return `${this.word()}: ${what}`;
  });

  toggle(): void {
    this.reader.toggle({
      key: this.key,
      text: this.text(),
      clipUrl: this.clipUrl(),
      lang: this.lang(),
    });
  }
}
