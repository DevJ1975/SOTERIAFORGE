import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import {
  AfterViewInit,
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  InjectionToken,
  NgZone,
  OnDestroy,
  computed,
  inject,
  input,
  signal,
  viewChild,
} from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import type ZoomMtgEmbedded from '@zoom/meetingsdk/embedded';
import { firstValueFrom } from 'rxjs';
import { ENGAGE_CONTROLS } from './engage-styles';
import type { ZoomJoin } from './engage-session.model';

/** The Meeting SDK's Component View module (`@zoom/meetingsdk/embedded`). */
export type ZoomSdk = typeof ZoomMtgEmbedded;
type ZoomClient = ReturnType<ZoomSdk['createClient']>;

/**
 * Loads the Zoom Meeting SDK only when a Zoom class is actually joined: it is several
 * megabytes (React included) and must stay out of the initial bundle. Tests replace it.
 */
export const ZOOM_SDK_LOADER = new InjectionToken<() => Promise<ZoomSdk>>('ZOOM_SDK_LOADER', {
  providedIn: 'root',
  factory: () => () => import('@zoom/meetingsdk/embedded').then((m) => m.default),
});

type Phase = 'loading' | 'joining' | 'joined' | 'error';

function failure(error: unknown, fallback: string): string {
  if (error instanceof HttpErrorResponse) {
    const body: unknown = error.error;
    if (body && typeof body === 'object' && 'detail' in body && typeof body.detail === 'string') {
      return body.detail;
    }
    return fallback;
  }
  // The SDK rejects with { type, reason, errorCode } rather than an Error.
  if (error && typeof error === 'object' && 'reason' in error && typeof error.reason === 'string') {
    return `${fallback} ${error.reason}`;
  }
  return error instanceof Error ? `${fallback} ${error.message}` : fallback;
}

/**
 * The class video when the session runs on Zoom: the Meeting SDK Component View,
 * embedded in the video area. The instructor who started the session joins as the
 * Zoom host (admit, mute, remove, spotlight, share, record live in Zoom's own
 * controls); everyone else joins as a participant. Forge's class controls stay outside.
 */
@Component({
  selector: 'assurance-session-zoom',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="zoom sf-pane" aria-label="Class video on Zoom">
      @if (phase() === 'loading' || phase() === 'joining') {
        <p class="eg-sub" role="status">
          {{ phase() === 'loading' ? 'Loading Zoom...' : 'Joining the Zoom meeting...' }}
        </p>
      }
      @if (phase() === 'error') {
        <div class="eg-alert" role="alert">
          <p>{{ error() }}</p>
          @if (fallbackUrl(); as url) {
            <p>
              <a class="eg-btn eg-btn--primary" [href]="url" target="_blank" rel="noopener">
                Open in Zoom
              </a>
              @if (host()) {
                <span class="eg-sub">Sign in as the class host account to keep host controls.</span>
              }
            </p>
          }
          <button type="button" class="eg-btn" (click)="retry()">Try again</button>
        </div>
      }
      <div #zoomRoot class="zoom-root" [class.zoom-root--idle]="phase() === 'error'"></div>
    </section>
  `,
  styles: [
    ENGAGE_CONTROLS,
    `
      .zoom {
        display: grid;
        gap: 12px;
      }
      .zoom-root {
        position: relative;
        min-height: 360px;
        background: var(--sf-dark-inset);
        border-radius: var(--sf-radius-md, 12px);
      }
      .zoom-root--idle {
        display: none;
      }
      .eg-alert p {
        margin: 0 0 8px;
      }
      a.eg-btn {
        display: inline-flex;
        align-items: center;
        margin-right: 12px;
        text-decoration: none;
      }
      a.eg-btn:focus-visible {
        outline: 3px solid rgba(220, 72, 27, 0.75);
        outline-offset: 2px;
      }
    `,
  ],
})
export class SessionZoomComponent implements AfterViewInit, OnDestroy {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;
  private readonly loadSdk = inject(ZOOM_SDK_LOADER);
  private readonly zone = inject(NgZone);
  private readonly root = viewChild.required<ElementRef<HTMLElement>>('zoomRoot');

  readonly sessionId = input.required<string>();

  protected readonly phase = signal<Phase>('loading');
  protected readonly error = signal('');
  private readonly join = signal<ZoomJoin | null>(null);
  protected readonly host = computed(() => this.join()?.role === 1);
  /** The meeting in Zoom's own web client, for when the embedded one cannot start. */
  protected readonly fallbackUrl = computed(() => {
    const join = this.join();
    if (!join) return '';
    return join.joinUrl || `https://zoom.us/wc/join/${encodeURIComponent(join.meetingNumber)}`;
  });

  private sdk?: ZoomSdk;
  private client?: ZoomClient;
  private attempt = 0;
  private destroyed = false;

  ngAfterViewInit(): void {
    void this.start();
  }

  ngOnDestroy(): void {
    this.destroyed = true;
    ++this.attempt;
    void this.teardown();
  }

  protected retry(): void {
    void this.teardown().then(() => this.start());
  }

  private async start(): Promise<void> {
    const attempt = ++this.attempt;
    const current = () => attempt === this.attempt && !this.destroyed;
    this.phase.set('loading');
    this.error.set('');
    try {
      if (!this.base) throw new Error('Configure the Forge API to use video classrooms.');
      const join = await firstValueFrom(
        this.http.get<ZoomJoin>(
          forgeApiUrl(this.base, `/api/engage/sessions/${this.sessionId()}/zoom`),
        ),
      );
      if (!current()) return;
      this.join.set(join);
      const sdk = await this.loadSdk();
      if (!current()) return;
      this.phase.set('joining');
      // Outside the zone: the SDK's own timers and sockets must not drive change
      // detection; the signals below still repaint this view.
      await this.zone.runOutsideAngular(async () => {
        const element = this.root().nativeElement;
        const width = Math.max(320, Math.min(element.clientWidth || 960, 1280));
        const client = sdk.createClient();
        this.sdk = sdk;
        this.client = client;
        await client.init({
          zoomAppRoot: element,
          language: 'en-US',
          patchJsMedia: true,
          leaveOnPageUnload: true,
          customize: {
            video: {
              isResizable: true,
              viewSizes: { default: { width, height: Math.round((width * 9) / 16) } },
            },
          },
        });
        if (!current()) return;
        await client.join({
          signature: join.signature,
          meetingNumber: join.meetingNumber,
          password: join.passcode,
          userName: join.userName,
          userEmail: join.userEmail || undefined,
          ...(join.zak ? { zak: join.zak } : {}),
        });
      });
      if (current()) this.phase.set('joined');
    } catch (error) {
      if (!current()) return;
      console.error('[Engage] Zoom join failed', error);
      this.error.set(failure(error, 'The Zoom meeting could not be opened here.'));
      this.phase.set('error');
    }
  }

  private async teardown(): Promise<void> {
    const sdk = this.sdk;
    const client = this.client;
    this.sdk = undefined;
    this.client = undefined;
    if (!sdk || !client) return;
    try {
      await client.leaveMeeting();
    } catch {
      // Not in a meeting (it failed to join, or Zoom already ended it).
    }
    try {
      sdk.destroyClient();
    } catch (error) {
      console.warn('[Engage] Zoom client cleanup failed', error);
    }
  }
}
