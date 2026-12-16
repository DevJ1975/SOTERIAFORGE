import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  afterNextRender,
  effect,
  inject,
  input,
  signal,
  viewChild,
} from '@angular/core';
import { LearningApi } from '@assurance/lms-core';

/** Whether the person asked their device for less motion (iOS, Android, desktop setting). */
function prefersReducedMotion(): boolean {
  return typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/** Data Saver / Low Data Mode on: don't spend a field worker's data on previews. */
function savingData(): boolean {
  const nav = navigator as Navigator & { connection?: { saveData?: boolean } };
  return !!nav.connection?.saveData;
}

/**
 * A folder's preview: a short muted clip over its poster still.
 *
 * Rules, each for a reason:
 * - Muted, inline and silent by design: browsers only autoplay muted video, and every
 *   point the clip makes is a caption burned into the picture.
 * - Plays only while it is on screen, so three folder cards don't download three videos
 *   at once on a phone, and stops when scrolled away.
 * - Never starts by itself when the person asked for reduced motion or Data Saver; they
 *   see the poster and can press play.
 * - Always has a pause button (WCAG 2.2.2: moving content longer than five seconds must
 *   be stoppable). The choice sticks for the visit.
 * - Decorative to screen readers: the folder card's text says everything the clip shows,
 *   so the video is hidden from them and only the button is announced.
 */
@Component({
  selector: 'assurance-folder-trailer',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="ft" [class.ft--large]="large()">
      @if (posterUrl(); as poster) {
        <img class="ft__media" [src]="poster" alt="" />
      }
      @if (videoUrl(); as src) {
        <video
          #video
          class="ft__media ft__video"
          [class.ft__video--on]="playing()"
          [src]="src"
          [attr.poster]="posterUrl()"
          muted
          [muted]="true"
          loop
          playsinline
          preload="none"
          aria-hidden="true"
          (playing)="playing.set(true)"
          (pause)="playing.set(false)"
        ></video>
        <button
          type="button"
          class="ft__toggle"
          [attr.aria-label]="(playing() ? 'Pause' : 'Play') + ' preview of ' + label()"
          [attr.aria-pressed]="playing()"
          (click)="toggle($event)"
        >
          @if (playing()) {
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <rect x="3" y="2" width="3.5" height="12" rx="1" />
              <rect x="9.5" y="2" width="3.5" height="12" rx="1" />
            </svg>
          } @else {
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 2.5v11l9-5.5z" /></svg>
          }
        </button>
      }
    </div>
  `,
  styles: [
    `
      .ft {
        position: relative;
        aspect-ratio: 16 / 9;
        overflow: hidden;
        border-radius: var(--sf-radius-md, 8px);
        background: #1e232b;
      }
      .ft__media {
        position: absolute;
        inset: 0;
        width: 100%;
        height: 100%;
        object-fit: cover;
        display: block;
      }
      /* The video fades in over the poster only once frames are actually playing, so a
         slow connection shows the still rather than a black box. */
      .ft__video {
        opacity: 0;
        transition: opacity 0.3s ease;
      }
      .ft__video--on {
        opacity: 1;
      }
      /* 44px hit area (touch target) around a smaller visible disc, top right where the
         trailers keep their captions clear. */
      .ft__toggle {
        position: absolute;
        right: 0.25rem;
        top: 0.25rem;
        width: 44px;
        height: 44px;
        border: 0;
        padding: 0;
        display: grid;
        place-items: center;
        color: #fff;
        background: transparent;
        cursor: pointer;
      }
      .ft__toggle::before {
        content: '';
        position: absolute;
        width: 32px;
        height: 32px;
        border-radius: 999px;
        background: rgb(17 20 26 / 72%);
      }
      .ft__toggle:focus-visible {
        outline: 3px solid var(--sf-ember, #dc481b);
        outline-offset: 2px;
      }
      .ft__toggle svg {
        position: relative;
        width: 12px;
        height: 12px;
        fill: currentColor;
      }
      @media (prefers-reduced-motion: reduce) {
        .ft__video {
          transition: none;
        }
      }
    `,
  ],
})
export class FolderTrailerComponent {
  private readonly api = inject(LearningApi);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly destroyRef = inject(DestroyRef);

  /** "asset:<id>" refs from the folder. */
  readonly trailerRef = input('');
  readonly trailerKind = input('');
  readonly posterRef = input('');
  /** The folder's name, for the play/pause button's label. */
  readonly label = input('');
  /** The folder page shows it bigger; the card keeps 16:9 at card width. */
  readonly large = input(false);

  protected readonly videoUrl = signal<string | null>(null);
  protected readonly posterUrl = signal<string | null>(null);
  protected readonly playing = signal(false);
  private readonly video = viewChild<ElementRef<HTMLVideoElement>>('video');

  /** Set once the person presses pause; scrolling back into view doesn't override it. */
  private pausedByPerson = prefersReducedMotion() || savingData();
  private visible = false;

  constructor() {
    effect(() => void this.resolve(this.trailerRef(), this.trailerKind(), this.posterRef()));
    // Start and stop with visibility. IntersectionObserver is everywhere the app runs;
    // without it (old test DOMs) the preview just waits for a press.
    afterNextRender(() => {
      if (typeof IntersectionObserver !== 'function') return;
      const observer = new IntersectionObserver(
        ([entry]) => {
          this.visible = entry.isIntersecting && entry.intersectionRatio >= 0.5;
          this.sync();
        },
        { threshold: [0, 0.5] },
      );
      observer.observe(this.host.nativeElement);
      this.destroyRef.onDestroy(() => observer.disconnect());
    });
    effect(() => {
      // When the video element appears (its URL arrived), apply the current state.
      if (this.video()) this.sync();
    });
  }

  protected toggle(event: Event): void {
    // The card around it is a link target in some layouts; a press here is only play/pause.
    event.preventDefault();
    event.stopPropagation();
    const el = this.video()?.nativeElement;
    if (!el) return;
    if (el.paused) {
      this.pausedByPerson = false;
      void el.play().catch(() => this.playing.set(false));
    } else {
      this.pausedByPerson = true;
      el.pause();
    }
  }

  private sync(): void {
    const el = this.video()?.nativeElement;
    if (!el) return;
    if (this.visible && !this.pausedByPerson) {
      // Autoplay can still be refused (iOS Low Power Mode): the poster stays, no error.
      void el.play().catch(() => this.playing.set(false));
    } else if (!el.paused) {
      el.pause();
    }
  }

  /** Signed URLs for the poster and clip. A missing or failed one just leaves it out. */
  private async resolve(trailer: string, kind: string, poster: string): Promise<void> {
    const url = async (ref: string): Promise<string | null> => {
      if (!ref.startsWith('asset:')) return null;
      try {
        return (await this.api.assetUrl(ref.slice('asset:'.length))).url;
      } catch {
        return null;
      }
    };
    const [p, t] = await Promise.all([url(poster), url(trailer)]);
    // A still used as the "trailer" (an author's choice) shows as the poster.
    this.posterUrl.set(p ?? (kind === 'image' ? t : null));
    this.videoUrl.set(kind === 'video' ? t : null);
  }
}
