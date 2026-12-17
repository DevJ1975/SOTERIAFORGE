import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { AuDebriefComponent } from './au-debrief.component';
import { Cmi5LauncherComponent } from './cmi5-launcher.component';
import {
  StandardsApi,
  type AuLaunch,
  type AuSession,
  type StandardsCompletion,
} from './standards-api';
import { detectWebGraphics, type WebGraphics } from './web-graphics';

/** How often the host asks the API what the content has reported. */
export const AU_POLL_MS = 3000;

/**
 * Launches a `cmi5` or `unity` lesson as a cmi5 Assignable Unit.
 *
 * The content reports straight to the API with its own session token
 * (docs/unity-cmi5-contract.md); this component never sees or relays statements.
 * It only polls the session so the lesson page can show the result.
 */
@Component({
  selector: 'assurance-managed-cmi5-player',
  standalone: true,
  imports: [Cmi5LauncherComponent, AuDebriefComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  styles: [
    `
      .au-retry {
        margin-top: var(--sf-space-3);
      }
      .au-no3d {
        padding: var(--sf-space-4);
        border: 1px solid var(--sf-line);
        border-radius: var(--sf-radius-xl);
      }
      .au-no3d h3 {
        margin: 0 0 var(--sf-space-2);
      }
      .au-no3d ul {
        margin: var(--sf-space-2) 0 var(--sf-space-3);
        padding-left: 1.25rem;
      }
    `,
  ],
  template: `
    @if (error()) {
      <p role="alert">{{ error() }}</p>
    }
    @if (launching()) {
      <p role="status">Opening lesson...</p>
    }
    @if (!launch() && !launching()) {
      @if (cannotDraw3d()) {
        <!-- Neither WebGPU nor WebGL 2 works here, so the sim would download and then
             show a black box. Say so in plain words; "Try anyway" covers a wrong guess. -->
        <div class="au-no3d" role="status">
          <h3>This 3D lesson can't run in this browser</h3>
          <p>Your browser has 3D graphics turned off, or it is too old.</p>
          <ul>
            <li>Update your browser (Chrome, Edge, Firefox or Safari).</li>
            <li>Turn on "hardware acceleration" (or "graphics acceleration") in its settings.</li>
            <li>Or open this lesson on another phone, tablet or computer.</li>
          </ul>
          <button type="button" class="sf-btn sf-btn--secondary" (click)="tryAnyway()">
            Try anyway
          </button>
        </div>
      } @else {
        <button type="button" class="sf-btn sf-btn--secondary" (click)="start()">
          Open lesson
        </button>
      }
    }
    @if (launch(); as l) {
      <assurance-cmi5-launcher
        [auUrl]="l.auUrl"
        [endpoint]="l.endpoint"
        [fetch]="l.fetch"
        [actor]="l.actor"
        [registration]="l.registration"
        [activityId]="l.activityId"
      />
      <p role="status">{{ status() }}</p>
      @if (debrief(); as d) {
        <assurance-au-debrief [session]="d" />
        <button
          type="button"
          class="sf-btn sf-btn--secondary au-retry"
          (click)="retry()"
          [disabled]="launching()"
        >
          Try again
        </button>
      }
    }
  `,
})
export class ManagedCmi5PlayerComponent {
  readonly lessonId = input.required<string>();
  /** Set from the arcade: launch today's daily challenge (same run for everyone). */
  readonly challenge = input<'daily' | undefined>(undefined);
  /**
   * The content is a Unity 3D build (a `unity` lesson). Before offering it, the player
   * checks that the browser can draw 3D at all (WebGPU or WebGL 2).
   */
  readonly needs3d = input(false);
  readonly completed = output<StandardsCompletion>();
  protected readonly launch = signal<AuLaunch | null>(null);
  protected readonly launching = signal(false);
  protected readonly error = signal('');
  protected readonly status = signal('');
  /** The run's result, once it is judged or the run is over. */
  protected readonly debrief = signal<AuSession | null>(null);
  /** What the browser can draw with, once checked (only for 3D content). */
  protected readonly graphics = signal<WebGraphics | null>(null);
  /** The learner chose to open the 3D lesson even though the check said no. */
  private readonly overridden = signal(false);
  protected readonly cannotDraw3d = computed(
    () => this.needs3d() && this.graphics() === 'none' && !this.overridden(),
  );
  private readonly api = inject(StandardsApi);
  private generation = 0;
  private timer: ReturnType<typeof setTimeout> | null = null;
  private reported = '';

  constructor() {
    inject(DestroyRef).onDestroy(() => this.reset());
    effect(() => {
      this.lessonId();
      this.reset();
    });
    effect(() => {
      if (!this.needs3d() || this.graphics() !== null) return;
      void detectWebGraphics().then((found) => this.graphics.set(found));
    });
  }

  protected tryAnyway(): void {
    this.overridden.set(true);
    void this.start();
  }

  private reset(): void {
    this.generation++;
    if (this.timer !== null) clearTimeout(this.timer);
    this.timer = null;
    this.reported = '';
    this.launch.set(null);
    this.launching.set(false);
    this.error.set('');
    this.status.set('');
    this.debrief.set(null);
  }

  /**
   * A new attempt with a fresh launch. The content stays on the page: a launcher whose
   * content supports it relaunches in place, so a large game isn't downloaded again.
   */
  protected async retry(): Promise<void> {
    if (this.launching()) return;
    this.generation++;
    if (this.timer !== null) clearTimeout(this.timer);
    this.timer = null;
    const generation = this.generation;
    this.reported = '';
    this.debrief.set(null);
    this.status.set('');
    this.error.set('');
    this.launching.set(true);
    try {
      const launch = await this.api.cmi5Launch(this.lessonId(), this.challenge());
      if (generation !== this.generation) return;
      this.launch.set(launch);
      this.schedule(launch.id, generation);
    } catch (error) {
      if (generation === this.generation) {
        this.error.set(error instanceof Error ? error.message : 'Could not open this lesson.');
      }
    } finally {
      if (generation === this.generation) this.launching.set(false);
    }
  }

  protected async start(): Promise<void> {
    if (this.launching()) return;
    this.reset();
    const generation = this.generation;
    this.launching.set(true);
    try {
      const launch = await this.api.cmi5Launch(this.lessonId(), this.challenge());
      const url = new URL(launch.auUrl);
      if (!['https:', 'http:'].includes(url.protocol) || url.origin === window.location.origin) {
        throw new Error('The API returned an invalid content launch.');
      }
      if (generation !== this.generation) return;
      this.launch.set(launch);
      this.schedule(launch.id, generation);
    } catch (error) {
      if (generation === this.generation) {
        this.error.set(error instanceof Error ? error.message : 'Could not open this lesson.');
      }
    } finally {
      if (generation === this.generation) this.launching.set(false);
    }
  }

  private schedule(sessionId: string, generation: number): void {
    this.timer = setTimeout(() => void this.poll(sessionId, generation), AU_POLL_MS);
  }

  private async poll(sessionId: string, generation: number): Promise<void> {
    let active = true;
    try {
      const session = await this.api.cmi5Session(sessionId);
      if (generation !== this.generation) return;
      active = session.active;
      if (!active || session.success !== null) this.debrief.set(session);
      if (session.completion) {
        // A later `passed` updates the score, so report every change once.
        const key = JSON.stringify(session.completion);
        if (key !== this.reported) {
          this.reported = key;
          this.completed.emit(session.completion);
        }
        this.status.set('Lesson complete. Your progress is saved.');
      } else if (session.success === false) {
        this.status.set('Not passed yet. You can try again.');
      } else if (!active) {
        this.status.set('This session has ended. Open the lesson again to continue.');
      }
    } catch {
      // A missed poll is harmless: the content reports to the API on its own.
    }
    if (generation === this.generation && active) this.schedule(sessionId, generation);
  }
}
