import { isPlatformBrowser } from '@angular/common';
import {
  AfterViewInit,
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  OnDestroy,
  PLATFORM_ID,
  inject,
  input,
  signal,
  viewChild,
} from '@angular/core';

/**
 * A short, muted, looping screen recording (an "animated screenshot").
 *
 * - Loads nothing until it scrolls near the viewport, then plays; pauses when it leaves.
 * - Never autoplays for visitors who ask for reduced motion: they see the still poster
 *   and can press play themselves.
 * - Always has a pause/play button, because it moves for longer than five seconds.
 * - `src` is the file path without extension: `<src>.webm`, `<src>.mp4` and `<src>.webp`
 *   (the poster) must all exist.
 */
@Component({
  selector: 'sf-loop-video',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <video
      #video
      muted
      loop
      playsinline
      disablepictureinpicture
      preload="none"
      [attr.poster]="src() + '.webp'"
      [attr.aria-label]="label()"
      [style.aspect-ratio]="ratio()"
    >
      <source [attr.src]="src() + '.webm'" type="video/webm" />
      <source [attr.src]="src() + '.mp4'" type="video/mp4" />
    </video>
    <button
      type="button"
      class="loop-video__toggle"
      [attr.aria-label]="playing() ? 'Pause animation' : 'Play animation'"
      (click)="toggle()"
    >
      @if (playing()) {
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M5 3h2v10H5zM9 3h2v10H9z" /></svg>
      } @else {
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M5 3l8 5-8 5z" /></svg>
      }
    </button>
  `,
  styles: `
    :host {
      position: relative;
      display: block;
    }
    video {
      display: block;
      width: 100%;
      height: auto;
      object-fit: cover;
      background: #0d0f12;
    }
    .loop-video__toggle {
      position: absolute;
      right: 0.6rem;
      bottom: 0.6rem;
      display: grid;
      place-items: center;
      width: 2.75rem;
      height: 2.75rem;
      padding: 0;
      border: 1px solid rgba(255, 255, 255, 0.25);
      border-radius: 50%;
      background: rgba(20, 23, 28, 0.72);
      backdrop-filter: blur(6px);
      color: #fff;
      cursor: pointer;
      opacity: 0.8;
      transition: opacity 0.2s;
    }
    .loop-video__toggle:hover,
    .loop-video__toggle:focus-visible {
      opacity: 1;
    }
    .loop-video__toggle:focus-visible {
      outline: 3px solid #f69a3c;
      outline-offset: 2px;
    }
    svg {
      width: 1rem;
      height: 1rem;
      fill: currentColor;
    }
  `,
})
export class LoopVideoComponent implements AfterViewInit, OnDestroy {
  /** Path without extension, e.g. `/assets/site/features/fire-pass`. */
  readonly src = input.required<string>();
  /** What the clip shows, for screen readers. */
  readonly label = input.required<string>();
  /** CSS aspect ratio of the clip, e.g. `16 / 9`, so the page doesn't jump. */
  readonly ratio = input('16 / 10');

  protected readonly playing = signal(false);
  private readonly video = viewChild.required<ElementRef<HTMLVideoElement>>('video');
  private readonly browser = isPlatformBrowser(inject(PLATFORM_ID));
  private observer?: IntersectionObserver;
  /** The visitor pressed pause: don't restart when it scrolls back into view. */
  private held = false;

  ngAfterViewInit(): void {
    if (!this.browser) return;
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
    if (reduce) this.held = true;
    if (typeof IntersectionObserver === 'undefined') {
      if (!this.held) this.play();
      return;
    }
    this.observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          if (!this.held) this.play();
        } else {
          this.pause();
        }
      },
      { rootMargin: '200px 0px' },
    );
    this.observer.observe(this.video().nativeElement);
  }

  ngOnDestroy(): void {
    this.observer?.disconnect();
  }

  protected toggle(): void {
    if (this.playing()) {
      this.held = true;
      this.pause();
    } else {
      this.held = false;
      this.play();
    }
  }

  private play(): void {
    const v = this.video().nativeElement;
    // Older browsers (and jsdom in the unit tests) return nothing from play() instead of
    // a promise, so only wait on it when there is one.
    const started = v.play() as Promise<void> | undefined;
    if (!started || typeof started.then !== 'function') {
      this.playing.set(!v.paused);
      return;
    }
    started.then(
      () => this.playing.set(true),
      () => this.playing.set(false),
    );
  }

  private pause(): void {
    this.video().nativeElement.pause();
    this.playing.set(false);
  }
}
