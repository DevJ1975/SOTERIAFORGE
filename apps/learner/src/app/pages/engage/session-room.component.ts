import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { ENGAGE_CONTROLS } from './engage-styles';
import {
  type CameraPolicy,
  type MediaSource,
  type MicPolicy,
  type PersonRight,
  type RoomPerson,
  type ScreenPolicy,
  type SeatRole,
  clock,
  timerRemainingMs,
} from './engage-session.model';
import { EngageSessionStore } from './engage-session.store';

/** Quick timer lengths, in seconds: the ones trainers reach for in a safety class. */
const TIMERS = [60, 120, 300];

const ROLE_LABEL: Record<SeatRole, string> = {
  host: 'Host',
  cohost: 'Co-host',
  observer: 'Observer',
  learner: 'Learner',
};

type Right = 'mic' | 'camera' | 'screen';
const RIGHT_SOURCE: Record<Right, MediaSource> = {
  mic: 'microphone',
  camera: 'camera',
  screen: 'screen_share',
};
const RIGHT_LABEL: Record<Right, string> = { mic: 'Mic', camera: 'Camera', screen: 'Share' };

/**
 * Room control: the trainer's panel for running a live class on Forge's own video.
 *
 * Class-wide rules (mics open / hands only / off, cameras, who may share), mute all,
 * the lobby and the lock, eyes up, a class timer, and one row per person with their
 * rights, role, spotlight and "call on". Shown to the host and co-hosts; the server
 * checks every action (apps/engage/views.py RoomControlView and ModerateView).
 *
 * Nothing here changes media directly: each press goes to Forge, Forge saves the rule
 * and tells the media server what each person may publish, and the new session state
 * comes back to every screen.
 */
@Component({
  selector: 'assurance-session-room',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { class: 'sf-pane' },
  template: `
    @if (store.state(); as s) {
      @if (s.room; as room) {
        <div class="eg-head">
          <h3 id="room-h">Room control</h3>
          <span class="eg-sub">{{ present() }} here now</span>
        </div>

        @if (onZoom()) {
          <p class="eg-sub">
            This class runs on Zoom: use Zoom's own controls for microphones, cameras, the waiting
            room and the lock. The timer, eyes up, spotlight and call on work here.
          </p>
        } @else {
          <section aria-labelledby="rules-h">
            <h4 id="rules-h">Class rules</h4>
            <div class="rule" role="group" aria-label="Microphones">
              <span class="rule__name">Mics</span>
              @for (option of micOptions; track option.value) {
                <button
                  type="button"
                  class="eg-btn"
                  [attr.aria-pressed]="room.micPolicy === option.value"
                  [disabled]="store.busy()"
                  (click)="setMic(option.value)"
                >
                  {{ option.label }}
                </button>
              }
            </div>
            <div class="rule" role="group" aria-label="Cameras">
              <span class="rule__name">Cameras</span>
              @for (option of cameraOptions; track option.value) {
                <button
                  type="button"
                  class="eg-btn"
                  [attr.aria-pressed]="room.cameraPolicy === option.value"
                  [disabled]="store.busy()"
                  (click)="setCamera(option.value)"
                >
                  {{ option.label }}
                </button>
              }
            </div>
            <div class="rule" role="group" aria-label="Screen sharing">
              <span class="rule__name">Sharing</span>
              @for (option of screenOptions; track option.value) {
                <button
                  type="button"
                  class="eg-btn"
                  [attr.aria-pressed]="room.screenPolicy === option.value"
                  [disabled]="store.busy()"
                  (click)="setScreen(option.value)"
                >
                  {{ option.label }}
                </button>
              }
            </div>
            <div class="row">
              <button
                type="button"
                class="eg-btn eg-btn--danger"
                [disabled]="store.busy()"
                (click)="store.control({ action: 'mute_all' })"
              >
                Mute everyone
              </button>
              <button
                type="button"
                class="eg-btn"
                [attr.aria-pressed]="room.locked"
                [disabled]="store.busy()"
                (click)="store.control({ action: room.locked ? 'unlock' : 'lock' })"
              >
                {{ room.locked ? 'Unlock class' : 'Lock class' }}
              </button>
              <button
                type="button"
                class="eg-btn"
                [attr.aria-pressed]="room.lobby"
                [disabled]="store.busy()"
                (click)="store.control({ action: room.lobby ? 'lobby_off' : 'lobby_on' })"
              >
                {{ room.lobby ? 'Turn lobby off' : 'Turn lobby on' }}
              </button>
            </div>
            @if (room.locked) {
              <p class="eg-sub">Locked: nobody new can join. People already in class can rejoin.</p>
            }
          </section>

          @if (room.lobby || lobby().length) {
            <section aria-labelledby="lobby-h">
              <h4 id="lobby-h">Waiting in the lobby ({{ lobby().length }})</h4>
              @if (lobby().length === 0) {
                <p class="eg-sub">Nobody is waiting.</p>
              } @else {
                <ul class="people">
                  @for (person of lobby(); track person.memberId) {
                    <li>
                      <span class="who">{{ person.name }}</span>
                      <span class="row">
                        <button
                          type="button"
                          class="eg-btn eg-btn--primary"
                          [attr.aria-label]="'Let ' + person.name + ' in'"
                          (click)="store.moderate(person.memberId, 'admit')"
                        >
                          Let in
                        </button>
                        <button
                          type="button"
                          class="eg-btn"
                          [attr.aria-label]="'Turn ' + person.name + ' away'"
                          (click)="store.moderate(person.memberId, 'deny')"
                        >
                          Turn away
                        </button>
                      </span>
                    </li>
                  }
                </ul>
              }
            </section>
          }
        }

        <section aria-labelledby="show-h">
          <h4 id="show-h">Focus</h4>
          <div class="row">
            <button
              type="button"
              class="eg-btn"
              [attr.aria-pressed]="room.eyesUp"
              [disabled]="store.busy()"
              (click)="store.control({ action: room.eyesUp ? 'eyes_down' : 'eyes_up' })"
            >
              {{ room.eyesUp ? 'Release eyes up' : 'Eyes up' }}
            </button>
            @if (room.spotlight; as lit) {
              <button
                type="button"
                class="eg-btn"
                [disabled]="store.busy()"
                (click)="store.control({ action: 'clear_spotlight' })"
              >
                End spotlight on {{ lit.name }}
              </button>
            }
            @if (room.calledOn; as floor) {
              <button
                type="button"
                class="eg-btn"
                [disabled]="store.busy()"
                (click)="store.control({ action: 'clear_call_on' })"
              >
                Thank {{ floor.name }} (end their turn)
              </button>
            }
          </div>
          <div class="row" role="group" aria-label="Class timer">
            @if (timerLeft() !== null) {
              <span class="eg-gold" role="timer">
                {{ room.timer?.label || 'Timer' }} {{ timerText() }}
              </span>
              <button
                type="button"
                class="eg-btn"
                [disabled]="store.busy()"
                (click)="store.control({ action: 'clear_timer' })"
              >
                Stop timer
              </button>
            } @else {
              @for (seconds of timers; track seconds) {
                <button
                  type="button"
                  class="eg-btn"
                  [disabled]="store.busy()"
                  [attr.aria-label]="'Start a ' + seconds / 60 + ' minute timer'"
                  (click)="store.control({ action: 'timer', seconds })"
                >
                  {{ seconds / 60 }} min
                </button>
              }
            }
          </div>
        </section>

        <section aria-labelledby="people-h">
          <h4 id="people-h">People ({{ people().length }})</h4>
          @if (people().length === 0) {
            <p class="eg-sub">Nobody has joined yet.</p>
          } @else {
            <ul class="people">
              @for (person of people(); track person.memberId) {
                <li class="person" [class.person--away]="!person.present">
                  <div class="person__top">
                    <span class="who">{{ person.name }}</span>
                    <span class="badge">{{ roleLabel(person.role) }}</span>
                    @if (!person.present) {
                      <span class="eg-sub">away</span>
                    }
                    @if (person.handRaised) {
                      <span class="badge badge--hand">Hand up</span>
                    }
                    @if (room.calledOn?.memberId === person.memberId) {
                      <span class="badge badge--floor">On the floor</span>
                    }
                  </div>
                  @if (person.role === 'learner' && !onZoom()) {
                    <div class="row" role="group" [attr.aria-label]="person.name + ' rights'">
                      @for (right of rights; track right) {
                        <button
                          type="button"
                          class="eg-btn chip"
                          [class.chip--on]="has(person, right)"
                          [attr.aria-label]="rightLabel(person, right)"
                          (click)="toggleRight(person, right)"
                        >
                          {{ label(right) }} {{ has(person, right) ? 'on' : 'off' }}
                          @if (person.overrides[right] !== null) {
                            <span aria-hidden="true">*</span>
                          }
                        </button>
                      }
                    </div>
                  }
                  <div class="row">
                    @if (person.role !== 'observer') {
                      <button
                        type="button"
                        class="eg-btn"
                        [attr.aria-label]="'Give ' + person.name + ' the floor'"
                        (click)="store.control({ action: 'call_on', memberId: person.memberId })"
                      >
                        Call on
                      </button>
                    }
                    <button
                      type="button"
                      class="eg-btn"
                      [attr.aria-label]="'Spotlight ' + person.name"
                      (click)="store.control({ action: 'spotlight', memberId: person.memberId })"
                    >
                      Spotlight
                    </button>
                    @if (isHost() && !onZoom()) {
                      <label class="role">
                        <span class="sf-visually-hidden">Role for {{ person.name }}</span>
                        <select
                          class="eg-input"
                          [value]="person.role"
                          (change)="setRole(person, $event)"
                        >
                          <option value="learner">Learner</option>
                          <option value="cohost">Co-host</option>
                          <option value="observer">Observer</option>
                        </select>
                      </label>
                    }
                  </div>
                </li>
              }
            </ul>
            <p class="eg-sub">* this person has their own setting, not the class rule.</p>
          }
        </section>
      }
    }
  `,
  styles: [
    ENGAGE_CONTROLS,
    `
      h4 {
        margin: 18px 0 8px;
        color: #fff;
        font-size: var(--sf-text-sm, 0.875rem);
      }
      section:first-of-type h4 {
        margin-top: 0;
      }
      .rule,
      .row {
        display: flex;
        align-items: center;
        gap: 8px;
        flex-wrap: wrap;
        margin-bottom: 8px;
      }
      .rule__name {
        min-width: 5.5rem;
        color: #fff;
        font-weight: var(--sf-weight-semibold, 600);
      }
      .people {
        display: grid;
        gap: 12px;
        margin: 0;
        padding: 0;
        list-style: none;
      }
      .person {
        padding: 10px 12px;
        border: 1px solid var(--sf-dark-line);
        border-radius: var(--sf-radius-md, 12px);
      }
      .person--away {
        opacity: 0.7;
      }
      .person__top {
        display: flex;
        align-items: center;
        gap: 8px;
        flex-wrap: wrap;
        margin-bottom: 8px;
      }
      .people li:not(.person) {
        display: flex;
        align-items: center;
        gap: 10px;
        flex-wrap: wrap;
      }
      .who {
        color: #fff;
        font-weight: var(--sf-weight-semibold, 600);
      }
      .badge {
        padding: 2px 8px;
        border-radius: 6px;
        border: 1px solid var(--sf-dark-line);
        font-size: 0.75rem;
        color: #fff;
      }
      .badge--hand {
        border-color: var(--sf-gold);
        color: var(--sf-gold);
      }
      .badge--floor {
        border-color: var(--sf-success);
        color: var(--sf-success);
      }
      .chip {
        min-width: 6.5rem;
      }
      .chip--on {
        border-color: var(--sf-success);
      }
      .role select {
        min-width: 8rem;
      }
    `,
  ],
})
export class SessionRoomComponent {
  protected readonly store = inject(EngageSessionStore);
  protected readonly timers = TIMERS;
  protected readonly rights: Right[] = ['mic', 'camera', 'screen'];
  protected readonly micOptions: { value: MicPolicy; label: string }[] = [
    { value: 'open', label: 'Open' },
    { value: 'hands_only', label: 'Hands only' },
    { value: 'off', label: 'Off' },
  ];
  protected readonly cameraOptions: { value: CameraPolicy; label: string }[] = [
    { value: 'allowed', label: 'Allowed' },
    { value: 'off', label: 'Off' },
  ];
  protected readonly screenOptions: { value: ScreenPolicy; label: string }[] = [
    { value: 'trainers_only', label: 'Trainers only' },
    { value: 'everyone', label: 'Everyone' },
  ];

  protected readonly onZoom = computed(() => this.store.state()?.provider === 'zoom');
  protected readonly isHost = computed(() => this.store.state()?.me.isHost ?? false);
  protected readonly people = computed(() => this.store.state()?.people ?? []);
  protected readonly lobby = computed(() => this.store.state()?.lobby ?? []);
  protected readonly present = computed(() => this.people().filter((p) => p.present).length);
  protected readonly timerLeft = computed(() =>
    timerRemainingMs(this.store.state()?.room, this.store.now()),
  );
  protected readonly timerText = computed(() => clock(this.timerLeft() ?? 0));
  /** The member whose role change is in flight, so a double change is not sent. */
  private readonly changing = signal('');

  protected roleLabel(role: SeatRole): string {
    return ROLE_LABEL[role];
  }

  protected label(right: Right): string {
    return RIGHT_LABEL[right];
  }

  protected has(person: RoomPerson, right: Right): boolean {
    return person.sources.includes(RIGHT_SOURCE[right]);
  }

  protected rightLabel(person: RoomPerson, right: Right): string {
    const on = this.has(person, right);
    return `${RIGHT_LABEL[right]} is ${on ? 'on' : 'off'} for ${person.name}. ${
      on ? 'Block' : 'Allow'
    } it.`;
  }

  /**
   * One press flips this person's right. When the flip lands back on what the class
   * rule gives them anyway, the exception is dropped ("class") rather than stored, so
   * the next class-wide change still reaches them.
   */
  protected toggleRight(person: RoomPerson, right: Right): void {
    const want = !this.has(person, right);
    const classGives = this.classAllows(right, person);
    const value: PersonRight = want === classGives ? 'class' : want ? 'allow' : 'block';
    void this.store.moderate(person.memberId, 'set_rights', { [right]: value });
  }

  private classAllows(right: Right, person: RoomPerson): boolean {
    const room = this.store.state()?.room;
    if (!room) return true;
    if (right === 'camera') return room.cameraPolicy === 'allowed';
    if (right === 'screen') return room.screenPolicy === 'everyone';
    if (room.micPolicy === 'open') return true;
    return room.micPolicy === 'hands_only' && room.calledOn?.memberId === person.memberId;
  }

  protected async setRole(person: RoomPerson, event: Event): Promise<void> {
    const role = (event.target as HTMLSelectElement).value as Exclude<SeatRole, 'host'>;
    if (role === person.role || this.changing()) return;
    this.changing.set(person.memberId);
    try {
      await this.store.moderate(person.memberId, 'set_role', { role });
    } finally {
      this.changing.set('');
    }
  }

  protected setMic(micPolicy: MicPolicy): void {
    void this.store.control({ action: 'policy', micPolicy });
  }

  protected setCamera(cameraPolicy: CameraPolicy): void {
    void this.store.control({ action: 'policy', cameraPolicy });
  }

  protected setScreen(screenPolicy: ScreenPolicy): void {
    void this.store.control({ action: 'policy', screenPolicy });
  }
}
