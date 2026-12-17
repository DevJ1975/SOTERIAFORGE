import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  InjectionToken,
  OnDestroy,
  computed,
  inject,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import { type CheckInfo, CheckStatus, ConnectionCheck } from 'livekit-client';
import { firstValueFrom } from 'rxjs';
import { ENGAGE_CONTROLS } from './engage-styles';

/**
 * "Check this device": can this phone, tablet or computer, on this network, take part
 * in a Forge live class?
 *
 * Plants often lock their Wi-Fi down so only normal web traffic gets out. Live video
 * then has to go through the media server's backup relay (TURN over TLS on port 443),
 * which looks like ordinary HTTPS. This page tries each step a real class needs and
 * shows a big green or red answer, so a trainer or the site's IT person can find out
 * *before* class day, and screenshot or copy the result for whoever runs the network.
 *
 * The heavy lifting is LiveKit's own `ConnectionCheck`; Forge only issues a token for a
 * private throwaway room (POST /api/engage/connection-check) and explains the results in
 * plain words. Nothing here touches a real classroom.
 */

/** The parts of LiveKit's ConnectionCheck this page uses (swapped for a fake in tests). */
export interface DeviceCheck {
  checkWebsocket(): Promise<CheckInfo>;
  checkWebRTC(): Promise<CheckInfo>;
  checkTURN(): Promise<CheckInfo>;
  checkPublishAudio(): Promise<CheckInfo>;
  checkPublishVideo(): Promise<CheckInfo>;
  checkConnectionProtocol(): Promise<CheckInfo>;
}

export const DEVICE_CHECK_FACTORY = new InjectionToken<(url: string, token: string) => DeviceCheck>(
  'DEVICE_CHECK_FACTORY',
  { providedIn: 'root', factory: () => (url, token) => new ConnectionCheck(url, token) },
);

type StepId = 'server' | 'video' | 'relay' | 'mic' | 'camera' | 'route';
type StepState = 'waiting' | 'running' | 'ok' | 'warn' | 'fail';

interface Step {
  id: StepId;
  /** What the step means, in plain words (shown and read aloud). */
  label: string;
  /** What to do if it fails. */
  help: string;
  /** A failure here means live classes will not work at all on this device/network. */
  required: boolean;
  run: (check: DeviceCheck) => Promise<CheckInfo>;
}

const STEPS: readonly Step[] = [
  {
    id: 'server',
    label: 'Reach the class server',
    help: 'The network blocks the class server. Ask IT to allow the video and turn addresses on port 443.',
    required: true,
    run: (c) => c.checkWebsocket(),
  },
  {
    id: 'video',
    label: 'Connect live video',
    help: 'Video could not connect the fast way. The backup route below may still work.',
    required: false,
    run: (c) => c.checkWebRTC(),
  },
  {
    id: 'relay',
    label: 'Backup route (port 443)',
    help: 'The backup route is blocked. Ask IT to allow TLS traffic to the turn address on port 443.',
    required: false,
    run: (c) => c.checkTURN(),
  },
  {
    id: 'mic',
    label: 'Microphone',
    help: 'Allow the microphone for this site in the browser settings, then check again.',
    required: true,
    run: (c) => c.checkPublishAudio(),
  },
  {
    id: 'camera',
    label: 'Camera',
    help: 'The camera did not start. You can still join a class without it.',
    required: false,
    run: (c) => c.checkPublishVideo(),
  },
  {
    id: 'route',
    label: 'Best connection type',
    help: 'Could not measure the connection. Classes may still work.',
    required: false,
    run: (c) => c.checkConnectionProtocol(),
  },
];

interface StepResult {
  state: StepState;
  /** LiveKit's own messages, kept for the "copy for IT" text. */
  logs: string[];
}

type Verdict = 'idle' | 'running' | 'ready' | 'limited' | 'blocked' | 'zoom';

@Component({
  selector: 'assurance-connection-check',
  standalone: true,
  imports: [RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="check" aria-labelledby="check-heading">
      <header class="eg-head">
        <h1 id="check-heading">Check this device</h1>
        <a routerLink="/engage" class="eg-btn back">Back to classes</a>
      </header>
      <p class="eg-sub">
        Find out if live classes will work on this device and this Wi-Fi. It takes about a minute
        and uses your camera and microphone for a few seconds. Nobody else can see or hear it.
      </p>

      <div class="verdict" [attr.data-verdict]="verdict()" role="status" aria-live="polite">
        <span class="verdict-icon" aria-hidden="true">{{ verdictIcon() }}</span>
        <p>{{ verdictText() }}</p>
        @if (verdict() !== 'idle' && verdict() !== 'running') {
          <button type="button" class="eg-btn" (click)="readAloud()">Listen</button>
        }
      </div>

      @if (error()) {
        <p role="alert" class="eg-alert">{{ error() }}</p>
      }

      <div class="actions">
        <button
          type="button"
          class="eg-btn eg-btn--primary"
          [disabled]="verdict() === 'running'"
          (click)="run()"
        >
          {{ verdict() === 'idle' ? 'Start the check' : 'Check again' }}
        </button>
        @if (verdict() !== 'idle' && verdict() !== 'running' && verdict() !== 'zoom') {
          <button type="button" class="eg-btn" (click)="copyForIt()">
            {{ copied() ? 'Copied' : 'Copy results for IT' }}
          </button>
        }
      </div>

      @if (verdict() !== 'zoom') {
        <ol class="steps">
          @for (step of steps; track step.id) {
            <li [attr.data-state]="results()[step.id].state">
              <span class="mark" aria-hidden="true">{{ mark(results()[step.id].state) }}</span>
              <span class="label">
                {{ step.label }}
                <span class="visually-hidden">: {{ stateWords(results()[step.id].state) }}</span>
              </span>
              @if (results()[step.id].state === 'fail' || results()[step.id].state === 'warn') {
                <span class="help">{{ step.help }}</span>
              }
            </li>
          }
        </ol>
      }
    </section>
  `,
  styles: [
    ENGAGE_CONTROLS,
    `
      .check {
        display: grid;
        gap: 1rem;
        max-width: 44rem;
        margin: 0 auto;
        padding: 1rem;
      }
      h1 {
        margin: 0;
        color: #fff;
      }
      .back {
        display: inline-flex;
        align-items: center;
        text-decoration: none;
      }
      .verdict {
        display: flex;
        align-items: center;
        gap: 1rem;
        padding: 1rem;
        border-radius: var(--sf-radius-lg, 14px);
        border: 1px solid var(--sf-dark-line, #2b2f36);
        background: var(--sf-dark-pane, #1f2228);
        color: #fff;
        font-size: var(--sf-text-md, 1rem);
      }
      .verdict p {
        margin: 0;
        flex: 1;
      }
      .verdict-icon {
        font-size: 2.5rem;
        line-height: 1;
      }
      .verdict[data-verdict='ready'] {
        border-color: var(--sf-success, #1f8a5b);
      }
      .verdict[data-verdict='limited'] {
        border-color: var(--sf-gold, #e0a526);
      }
      .verdict[data-verdict='blocked'] {
        border-color: var(--sf-danger, #c0392b);
      }
      .actions {
        display: flex;
        gap: 0.75rem;
        flex-wrap: wrap;
      }
      .steps {
        list-style: none;
        padding: 0;
        margin: 0;
        display: grid;
        gap: 0.5rem;
      }
      .steps li {
        display: grid;
        grid-template-columns: 2.25rem 1fr;
        gap: 0.25rem 0.75rem;
        align-items: center;
        padding: 0.75rem 1rem;
        border-radius: var(--sf-radius-md, 12px);
        background: var(--sf-dark-inset, #15171b);
        color: #fff;
      }
      .mark {
        font-size: 1.5rem;
        text-align: center;
      }
      .help {
        grid-column: 2;
        color: var(--sf-dark-text);
        font-size: var(--sf-text-sm, 0.875rem);
      }
      [data-state='fail'] .mark {
        color: var(--sf-danger, #c0392b);
      }
      [data-state='ok'] .mark {
        color: var(--sf-success, #1f8a5b);
      }
      [data-state='warn'] .mark {
        color: var(--sf-gold, #e0a526);
      }
      .visually-hidden {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip: rect(0 0 0 0);
        white-space: nowrap;
      }
    `,
  ],
})
export class ConnectionCheckComponent implements OnDestroy {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;
  private readonly makeCheck = inject(DEVICE_CHECK_FACTORY);
  private destroyed = false;

  readonly steps = STEPS;
  readonly verdict = signal<Verdict>('idle');
  readonly error = signal('');
  readonly copied = signal(false);
  readonly results = signal<Record<StepId, StepResult>>(emptyResults());

  readonly verdictIcon = computed(() => {
    switch (this.verdict()) {
      case 'ready':
        return '✅';
      case 'limited':
        return '⚠️';
      case 'blocked':
        return '⛔';
      case 'running':
        return '⏳';
      default:
        return '🎥';
    }
  });

  readonly verdictText = computed(() => {
    switch (this.verdict()) {
      case 'running':
        return 'Checking. Please wait about a minute.';
      case 'ready':
        return 'This device is ready for live classes.';
      case 'limited':
        return 'Live classes will work here, but something needs a fix. See the yellow and red lines below.';
      case 'blocked':
        return 'Live classes will not work here yet. Show this page to your IT team.';
      case 'zoom':
        return 'Your company runs live classes on Zoom, so there is nothing to check here.';
      default:
        return 'Press Start to check this device.';
    }
  });

  ngOnDestroy(): void {
    // A check still running finishes on its own; we just stop updating the page.
    this.destroyed = true;
    if (typeof speechSynthesis !== 'undefined') speechSynthesis.cancel();
  }

  async run(): Promise<void> {
    this.error.set('');
    this.copied.set(false);
    this.results.set(emptyResults());
    this.verdict.set('running');

    let credentials: { provider: 'livekit' | 'zoom'; serverUrl?: string; token?: string };
    try {
      if (!this.base) throw new Error('Configure the Forge API to check this device.');
      credentials = await firstValueFrom(
        this.http.post<typeof credentials>(
          forgeApiUrl(this.base, '/api/engage/connection-check'),
          {},
        ),
      );
    } catch (error) {
      // Could not even ask Forge: that is the first step failing.
      this.update('server', { state: 'fail', logs: [describe(error)] });
      this.error.set(describe(error));
      this.verdict.set('blocked');
      return;
    }
    if (credentials.provider === 'zoom') {
      this.verdict.set('zoom');
      return;
    }
    if (!credentials.serverUrl || !credentials.token) {
      this.error.set('The server did not send check details. Try again later.');
      this.verdict.set('blocked');
      return;
    }

    const check = this.makeCheck(credentials.serverUrl, credentials.token);
    for (const step of STEPS) {
      if (this.destroyed) return;
      // If the server is unreachable nothing else can work; don't make people wait.
      if (step.id !== 'server' && this.results().server.state === 'fail') {
        this.update(step.id, {
          state: 'fail',
          logs: ['Skipped: the class server was not reachable.'],
        });
        continue;
      }
      this.update(step.id, { state: 'running', logs: [] });
      try {
        const info = await step.run(check);
        this.update(step.id, {
          state: stateOf(info, step.required),
          logs: info.logs.map((log) => `${log.level}: ${log.message}`),
        });
      } catch (error) {
        this.update(step.id, { state: step.required ? 'fail' : 'warn', logs: [describe(error)] });
      }
    }
    if (!this.destroyed) this.verdict.set(verdictOf(this.results()));
  }

  /** Read the answer aloud: many learners find listening easier than reading. */
  readAloud(): void {
    if (typeof speechSynthesis === 'undefined') return;
    speechSynthesis.cancel();
    speechSynthesis.speak(new SpeechSynthesisUtterance(this.verdictText()));
  }

  /** Plain text an IT person can paste into a ticket: every step, its result and logs. */
  async copyForIt(): Promise<void> {
    const results = this.results();
    const lines = [
      `Forge live class device check: ${this.verdictText()}`,
      `When: ${new Date().toISOString()}`,
      `Browser: ${typeof navigator === 'undefined' ? 'unknown' : navigator.userAgent}`,
      '',
      ...STEPS.flatMap((step) => [
        `${this.mark(results[step.id].state)} ${step.label}: ${this.stateWords(results[step.id].state)}`,
        ...results[step.id].logs.map((log) => `    ${log}`),
      ]),
    ];
    try {
      await navigator.clipboard.writeText(lines.join('\n'));
      this.copied.set(true);
    } catch {
      this.error.set('Could not copy. Take a screenshot of this page instead.');
    }
  }

  mark(state: StepState): string {
    return { waiting: '•', running: '…', ok: '✓', warn: '!', fail: '✗' }[state];
  }

  stateWords(state: StepState): string {
    return {
      waiting: 'not checked yet',
      running: 'checking',
      ok: 'works',
      warn: 'needs attention',
      fail: 'does not work',
    }[state];
  }

  private update(id: StepId, result: StepResult): void {
    if (this.destroyed) return;
    this.results.update((all) => ({ ...all, [id]: result }));
  }
}

function emptyResults(): Record<StepId, StepResult> {
  const results = {} as Record<StepId, StepResult>;
  for (const step of STEPS) results[step.id] = { state: 'waiting', logs: [] };
  return results;
}

/** LiveKit marks a check SUCCESS even with warnings; show those as yellow. */
function stateOf(info: CheckInfo, required: boolean): StepState {
  if (info.status === CheckStatus.FAILED) return required ? 'fail' : 'warn';
  if (info.status === CheckStatus.SKIPPED) return 'warn';
  return info.logs.some((log) => log.level !== 'info') ? 'warn' : 'ok';
}

/**
 * The overall answer. Live video needs *either* the direct route or the backup relay:
 * on locked-down plant Wi-Fi the direct route fails and the relay is what saves the day,
 * so only both failing blocks a class.
 */
export function verdictOf(results: Record<StepId, StepResult>): Verdict {
  const failed = (id: StepId) => results[id].state === 'fail' || results[id].state === 'warn';
  if (results.server.state === 'fail' || results.mic.state === 'fail') return 'blocked';
  if (failed('video') && failed('relay')) return 'blocked';
  const anyIssue = STEPS.some((step) => results[step.id].state !== 'ok');
  return anyIssue ? 'limited' : 'ready';
}

function describe(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    const body: unknown = error.error;
    if (body && typeof body === 'object' && 'detail' in body && typeof body.detail === 'string') {
      return body.detail;
    }
    return error.status === 0
      ? 'Could not reach Forge from this network.'
      : `Forge answered with an error (${error.status}).`;
  }
  return error instanceof Error ? error.message : 'Something went wrong.';
}
