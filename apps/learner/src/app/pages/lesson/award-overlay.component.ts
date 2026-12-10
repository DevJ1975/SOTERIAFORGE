import {
  ChangeDetectionStrategy,
  Component,
  OnDestroy,
  ElementRef,
  afterNextRender,
  computed,
  inject,
  input,
  output,
  viewChild,
} from '@angular/core';
import type { ApiAward } from '@assurance/lms-core';
import { SfAvatarFx, SfIconComponent, reactionForAward } from '@assurance/ui';
import { LearnerProfileStore } from '../../services/learner-profile.store';

/**
 * What a first completion earned (forge_award.jpg): XP, a level-up, a streak extension.
 * A modal dialog: focus moves to Continue, Escape and the scrim close it, and focus
 * returns to the trigger on close.
 *
 * The learner's own avatar cheers in the middle (hop for a lesson, double hop for a
 * course, gold ring for a badge, coin flip for a level-up), with the medal pinned to
 * it. With no picture it shows the medal alone. On close, the top-bar avatar plays the
 * same reaction so the moment carries back to the page.
 */
@Component({
  selector: 'assurance-award-overlay',
  standalone: true,
  imports: [SfIconComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '(document:keydown.escape)': 'closed.emit()' },
  template: `
    <div class="ao" (click)="closed.emit()">
      <div
        class="ao__panel"
        role="dialog"
        aria-modal="true"
        aria-labelledby="ao-title"
        (click)="$event.stopPropagation()"
      >
        <p class="ao__eyebrow">{{ eyebrow() }}</p>
        @if (profile.liveAvatarSrc(); as src) {
          <div class="ao__hero" [attr.data-kind]="reaction()" aria-hidden="true">
            <span class="ao__rays"></span>
            <span
              class="ao__avatar sf-avfx"
              [class.sf-avfx--photo]="profile.avatar() === 'photo'"
              [attr.data-avfx]="reaction()"
            >
              <img [src]="src" alt="" width="132" height="132" />
            </span>
            <span class="ao__pin">
              <sf-icon name="badge-shield-check" size="sm" [strokeWidth]="2.25" />
            </span>
          </div>
        } @else {
          <div class="ao__medal" aria-hidden="true">
            <sf-icon name="badge-shield-check" size="lg" [strokeWidth]="2" />
          </div>
        }
        <h2 class="ao__title" id="ao-title">
          @if (award().awarded > 0) {
            +{{ award().awarded }} XP
          } @else {
            Nice work
          }
        </h2>
        <p class="ao__line">
          @if (award().leveledUp) {
            You reached level {{ award().level }}.
          } @else {
            Level {{ award().level }} · {{ award().totalXp }} XP in total.
          }
        </p>
        <ul class="ao__chips">
          @if (award().streakExtended) {
            <li class="ao__chip">
              Streak: {{ award().streakDays }} {{ award().streakDays === 1 ? 'day' : 'days' }}
            </li>
          }
          @if (award().leveledUp) {
            <li class="ao__chip">Level {{ award().level }}</li>
          }
          @for (badge of award().badges; track badge.id) {
            <li class="ao__chip">
              {{ badge.kind === 'credential' ? 'Credential' : 'Badge' }}: {{ badge.name }}
            </li>
          }
        </ul>
        <button #cta type="button" class="sf-btn sf-btn--primary" (click)="closed.emit()">
          Continue
        </button>
      </div>
    </div>
  `,
  styles: [
    `
      .ao {
        position: fixed;
        inset: 0;
        z-index: 1000;
        display: grid;
        place-items: center;
        padding: var(--sf-space-4);
        background: rgba(27, 30, 35, 0.82);
      }
      .ao__panel {
        display: grid;
        justify-items: center;
        gap: var(--sf-space-3);
        max-width: 26rem;
        text-align: center;
        color: #fff;
        animation: ao-in var(--sf-dur-slow) var(--sf-ease);
      }
      .ao__eyebrow {
        margin: 0;
        letter-spacing: 0.16em;
        text-transform: uppercase;
        font-size: var(--sf-text-sm);
        font-weight: var(--sf-weight-bold);
        color: var(--sf-gold);
      }
      .ao__medal {
        width: 132px;
        height: 132px;
        border-radius: 50%;
        display: grid;
        place-items: center;
        background: var(--sf-grad-badge);
        border: 3px solid var(--sf-flame);
        box-shadow: var(--sf-shadow-badge);
        color: #fff;
      }
      .ao__medal sf-icon {
        transform: scale(2.2);
      }
      .ao__hero {
        position: relative;
        width: 132px;
        height: 132px;
        margin: var(--sf-space-3) 0;
        display: grid;
        place-items: center;
      }
      .ao__rays {
        position: absolute;
        inset: -46px;
        border-radius: 50%;
        background: repeating-conic-gradient(
          from 0deg,
          rgb(255 199 116 / 0.28) 0deg 9deg,
          transparent 9deg 30deg
        );
        mask: radial-gradient(circle, #000 35%, transparent 70%);
        animation: ao-rays 24s linear infinite;
      }
      .ao__hero[data-kind='lesson'] .ao__rays {
        background: repeating-conic-gradient(
          from 0deg,
          rgb(246 154 60 / 0.24) 0deg 9deg,
          transparent 9deg 30deg
        );
      }
      .ao__avatar {
        width: 132px;
        height: 132px;
        border-radius: 50%;
        overflow: hidden;
        border: 3px solid var(--sf-flame);
        box-shadow: var(--sf-shadow-badge);
        background: var(--sf-grad-badge);
      }
      .ao__avatar img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        display: block;
      }
      .ao__avatar[data-avfx] {
        animation-delay: 350ms;
      }
      .ao__hero[data-kind='badge'] .ao__avatar,
      .ao__hero[data-kind='level'] .ao__avatar {
        border-color: var(--sf-gold);
      }
      .ao__pin {
        position: absolute;
        right: -4px;
        bottom: -4px;
        z-index: 2;
        width: 44px;
        height: 44px;
        border-radius: 50%;
        display: grid;
        place-items: center;
        background: var(--sf-grad-badge);
        border: 3px solid var(--sf-ink, #1b1e23);
        color: #fff;
        animation: ao-pin 500ms var(--sf-ease) 900ms both;
      }
      @keyframes ao-rays {
        to {
          transform: rotate(360deg);
        }
      }
      @keyframes ao-pin {
        from {
          opacity: 0;
          transform: scale(0.3) rotate(-30deg);
        }
      }
      @media (prefers-reduced-motion: reduce) {
        .ao__rays,
        .ao__pin {
          animation: none;
        }
      }
      .ao__title {
        margin: 0;
        font-size: 44px;
        font-weight: var(--sf-weight-black);
      }
      .ao__line {
        margin: 0;
      }
      .ao__chips {
        display: flex;
        flex-wrap: wrap;
        justify-content: center;
        gap: 8px;
        margin: 0;
        padding: 0;
        list-style: none;
      }
      .ao__chip {
        padding: 6px 12px;
        border-radius: var(--sf-radius-sm);
        background: var(--sf-dark-pane);
        color: var(--sf-gold);
        font-weight: var(--sf-weight-semibold);
        font-size: var(--sf-text-sm);
      }
      @keyframes ao-in {
        from {
          opacity: 0;
          transform: scale(0.94);
        }
      }
    `,
  ],
})
export class AwardOverlayComponent implements OnDestroy {
  readonly award = input.required<ApiAward>();
  /** This completion finished the whole course. */
  readonly courseCompleted = input(false);
  readonly closed = output<void>();

  protected readonly profile = inject(LearnerProfileStore);
  private readonly fx = inject(SfAvatarFx);

  protected readonly reaction = computed(() =>
    reactionForAward({ ...this.award(), courseCompleted: this.courseCompleted() }),
  );
  protected readonly eyebrow = computed(() => {
    if (this.award().leveledUp) return 'Level up';
    return this.courseCompleted() ? 'Course complete' : 'Lesson complete';
  });

  private readonly cta = viewChild.required<ElementRef<HTMLButtonElement>>('cta');
  private readonly opener = document.activeElement as HTMLElement | null;

  constructor() {
    afterNextRender(() => this.cta().nativeElement.focus());
  }

  ngOnDestroy(): void {
    this.opener?.focus();
    this.fx.celebrate(this.reaction());
  }
}
