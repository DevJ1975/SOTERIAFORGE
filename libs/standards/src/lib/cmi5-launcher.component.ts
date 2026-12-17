import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  PLATFORM_ID,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import { DomSanitizer, SafeResourceUrl } from '@angular/platform-browser';
import { buildLaunchUrl } from './cmi5';

/**
 * Cmi5LauncherComponent
 *
 * Launches a cmi5 Assignable Unit (AU) inside a sandboxed responsive iframe.
 *
 * The component builds the cmi5 launch URL from the provided parameters using
 * `buildLaunchUrl` and renders the AU in an iframe. Per the cmi5 specification,
 * the AU is responsible for sending xAPI statements directly to the LRS using
 * the `endpoint` and `fetch` token it receives via query parameters — this
 * component does *not* intercept those statements.
 *
 * The `completed` output is a lightweight side-channel for the host to know
 * when the AU reports completion (if the AU emits a `window.postMessage` with
 * `{type: 'cmi5:completed'}`). Authoritative completion tracking runs through
 * the LRS pipeline.
 *
 * Relaunch in place: content that posts `{type: 'forge:ready', payload: {relaunch: true}}`
 * from its frame can take a new launch without reloading. When the launch inputs then
 * change to the same content (same page, same `run`), the new launch URL is posted to
 * the frame as `{type: 'forge:relaunch', url}` and the frame is left loaded, which spares
 * a large game its download. Any other change, or content that never said it can,
 * reloads the frame as before.
 *
 * Selector: `assurance-cmi5-launcher`
 */
@Component({
  selector: 'assurance-cmi5-launcher',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (isBrowser) {
      <div
        #wrapper
        class="assurance-cmi5-launcher__wrapper"
        [class.assurance-cmi5-launcher__wrapper--filled]="filled()"
      >
        <!-- What the frame may do. allow-pointer-lock lets a 3D sim hold the mouse
             for look-around on a computer (Unity's Cursor.lockState); everything else
             stays as it was. In allow=, fullscreen, gamepad and autoplay are handed to
             the content. WebGPU and WebGL need no entry: no browser puts them behind
             an iframe permission, so the sim gets whichever the browser has. -->
        <iframe
          #frame
          class="assurance-cmi5-launcher__frame"
          [src]="safeLaunchUrl()"
          title="cmi5 content"
          sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-modals allow-pointer-lock"
          allow="fullscreen; gamepad; autoplay"
          allowfullscreen
          loading="lazy"
        ></iframe>
        <button
          type="button"
          class="assurance-cmi5-launcher__expand"
          (click)="toggleFullScreen()"
          [attr.aria-pressed]="expanded()"
        >
          {{ expanded() ? 'Exit full screen' : 'Full screen' }}
        </button>
      </div>
    }
  `,
  styles: [
    `
      :host {
        display: block;
        width: 100%;
      }
      .assurance-cmi5-launcher__wrapper {
        position: relative;
        width: 100%;
        aspect-ratio: 16 / 9;
        background: #000;
        border-radius: 4px;
        overflow: hidden;
      }
      .assurance-cmi5-launcher__wrapper:fullscreen,
      .assurance-cmi5-launcher__wrapper--filled {
        aspect-ratio: auto;
        width: 100%;
        height: 100%;
        border-radius: 0;
      }
      .assurance-cmi5-launcher__wrapper--filled {
        position: fixed;
        inset: 0;
        z-index: 1000;
        height: 100dvh;
      }
      .assurance-cmi5-launcher__expand {
        position: absolute;
        top: 8px;
        right: 8px;
        padding: 6px 12px;
        border: 1px solid rgba(255, 255, 255, 0.5);
        border-radius: 6px;
        background: rgba(0, 0, 0, 0.55);
        color: #fff;
        font: inherit;
        font-size: 0.875rem;
        cursor: pointer;
        opacity: 0.75;
      }
      .assurance-cmi5-launcher__expand:hover,
      .assurance-cmi5-launcher__expand:focus-visible {
        opacity: 1;
      }
      .assurance-cmi5-launcher__frame {
        position: absolute;
        inset: 0;
        width: 100%;
        height: 100%;
        border: none;
      }
    `,
  ],
})
export class Cmi5LauncherComponent {
  // ---------------------------------------------------------------------------
  // Inputs
  // ---------------------------------------------------------------------------

  /** Base URL of the Assignable Unit (AU). Must be an absolute URL. */
  readonly auUrl = input.required<string>();

  /** xAPI LRS endpoint URL. */
  readonly endpoint = input<string>('');

  /** Token fetch URL the AU calls to obtain a one-time LRS auth token. */
  readonly fetch = input<string>('');

  /** JSON-serialised xAPI Actor object for the learner. */
  readonly actor = input<string>('');

  /** Registration UUID linking this launch to an enrolment. */
  readonly registration = input<string>('');

  /** Activity IRI identifying the AU (the learning object). */
  readonly activityId = input<string>('');

  // ---------------------------------------------------------------------------
  // Outputs
  // ---------------------------------------------------------------------------

  /**
   * Emitted when the AU signals completion via `window.postMessage`.
   * NOTE: authoritative completion is tracked via xAPI/LRS — this output is a
   * convenience hook for host-page UX updates only.
   */
  readonly completed = output<{ completed: boolean }>();

  // ---------------------------------------------------------------------------
  // Private state
  // ---------------------------------------------------------------------------

  private readonly sanitizer = inject(DomSanitizer);
  private readonly platformId = inject(PLATFORM_ID);
  private readonly frame = viewChild<ElementRef<HTMLIFrameElement>>('frame');
  private readonly wrapper = viewChild<ElementRef<HTMLDivElement>>('wrapper');

  /** The browser shows the content full screen. */
  private readonly nativeFull = signal(false);
  /** Full screen isn't available (an iPhone allows it only for video), so the content fills the window instead. */
  readonly filled = signal(false);
  readonly expanded = computed(() => this.nativeFull() || this.filled());

  readonly isBrowser: boolean = isPlatformBrowser(this.platformId);

  /** The URL the frame was loaded with; a relaunch in place leaves it unchanged. */
  private readonly frameUrl = signal('');
  /** The loaded content said it can take a relaunch (`forge:ready`). */
  private relaunchable = false;

  /** The launch URL the inputs describe now. */
  readonly launchUrl = computed(() =>
    buildLaunchUrl(this.auUrl(), {
      endpoint: this.endpoint(),
      fetch: this.fetch(),
      actor: this.actor(),
      registration: this.registration(),
      activityId: this.activityId(),
    }),
  );

  constructor() {
    effect(() => {
      const next = this.launchUrl();
      const loaded = untracked(this.frameUrl);
      const target = this.frame()?.nativeElement.contentWindow;
      if (next === loaded) return;
      if (loaded && this.relaunchable && target && sameContent(next, loaded)) {
        target.postMessage({ type: 'forge:relaunch', url: next }, new URL(loaded).origin);
        return;
      }
      this.relaunchable = false;
      this.frameUrl.set(next);
    });
    if (!this.isBrowser) return;
    const onMessage = (ev: MessageEvent): void => {
      const own = this.frame()?.nativeElement.contentWindow;
      if (!own || ev.source !== own) return;
      const data = ev.data as { type?: unknown; payload?: { relaunch?: unknown } } | null;
      if (data?.type === 'forge:ready' && data.payload?.relaunch === true) this.relaunchable = true;
    };
    window.addEventListener('message', onMessage);
    const onFullScreen = (): void => {
      const box = this.wrapper()?.nativeElement;
      this.nativeFull.set(!!box && document.fullscreenElement === box);
    };
    const onKey = (ev: KeyboardEvent): void => {
      if (ev.key === 'Escape' && this.filled()) this.filled.set(false);
    };
    document.addEventListener('fullscreenchange', onFullScreen);
    document.addEventListener('keydown', onKey);
    inject(DestroyRef).onDestroy(() => {
      window.removeEventListener('message', onMessage);
      document.removeEventListener('fullscreenchange', onFullScreen);
      document.removeEventListener('keydown', onKey);
    });
  }

  /** Shows the content full screen, or fills the window where the browser can't; a second press goes back. */
  async toggleFullScreen(): Promise<void> {
    const box = this.wrapper()?.nativeElement;
    if (!box) return;
    if (this.filled()) {
      this.filled.set(false);
    } else if (document.fullscreenElement) {
      await document.exitFullscreen().catch(() => undefined);
    } else if (typeof box.requestFullscreen === 'function' && document.fullscreenEnabled) {
      await box.requestFullscreen().catch(() => this.filled.set(true));
    } else {
      this.filled.set(true);
    }
    // Keys go to the game, not to the button.
    this.frame()?.nativeElement.focus();
  }

  // ---------------------------------------------------------------------------
  // Computed safe launch URL
  // ---------------------------------------------------------------------------

  /**
   * Builds the full cmi5 launch URL and wraps it in a `SafeResourceUrl`.
   * Evaluated reactively whenever any input signal changes.
   */
  readonly safeLaunchUrl: () => SafeResourceUrl = computed(() =>
    this.sanitizer.bypassSecurityTrustResourceUrl(this.frameUrl()),
  );
}

/** Same origin and page, and the same `run` parameter: a new attempt at the same content. */
export function sameContent(a: string, b: string): boolean {
  try {
    const x = new URL(a);
    const y = new URL(b);
    return (
      x.origin === y.origin &&
      x.pathname === y.pathname &&
      x.searchParams.get('run') === y.searchParams.get('run')
    );
  } catch {
    return false;
  }
}
