import { DestroyRef, Injectable, inject, signal } from '@angular/core';

/**
 * A one-off avatar reaction. Each maps to a CSS animation on `.sf-avfx[data-avfx]`
 * (libs/ui/src/styles/forge/forge-shell.css):
 * - `hello`: picked a new picture (a small pop).
 * - `lesson`: finished a lesson (a hop and an ember ring).
 * - `course`: finished a course (a double hop and a flame ring).
 * - `badge`: earned a badge or credential (a hop and a gold ring).
 * - `level`: levelled up (a coin flip and a gold ring).
 */
export type SfAvatarReaction = 'hello' | 'lesson' | 'course' | 'badge' | 'level';

/** How long a reaction stays on the avatar; matches the longest keyframes. */
export const SF_AVATAR_REACTION_MS = 1600;

/**
 * Drives avatar motion across the app: which reaction is playing, and whether the
 * learner asked for reduced motion (then the app shows the still artwork, and
 * reactions become a short glow with no movement).
 *
 * Reactions are signals rather than events so any avatar on screen (top bar, rail,
 * profile) can bind `[attr.data-avfx]="fx.reaction()"` and play together.
 */
@Injectable({ providedIn: 'root' })
export class SfAvatarFx {
  private readonly reactionState = signal<SfAvatarReaction | null>(null);
  private readonly reducedState = signal(false);
  private timers: ReturnType<typeof setTimeout>[] = [];

  /** The reaction playing now, or `null`. */
  readonly reaction = this.reactionState.asReadonly();
  /** `true` when the device asks for reduced motion (`prefers-reduced-motion: reduce`). */
  readonly reducedMotion = this.reducedState.asReadonly();

  constructor() {
    const mq = globalThis.matchMedia?.('(prefers-reduced-motion: reduce)');
    if (!mq) return;
    this.reducedState.set(mq.matches);
    const onChange = (e: MediaQueryListEvent) => this.reducedState.set(e.matches);
    mq.addEventListener?.('change', onChange);
    inject(DestroyRef).onDestroy(() => {
      mq.removeEventListener?.('change', onChange);
      this.clearTimers();
    });
  }

  /**
   * Plays a reaction on every avatar on screen. Calling it again while one plays
   * restarts it (the attribute is cleared for a tick so the CSS animation re-runs).
   */
  celebrate(kind: SfAvatarReaction): void {
    this.clearTimers();
    this.reactionState.set(null);
    this.timers.push(
      setTimeout(() => {
        this.reactionState.set(kind);
        this.timers.push(setTimeout(() => this.reactionState.set(null), SF_AVATAR_REACTION_MS));
      }, 20),
    );
  }

  private clearTimers(): void {
    for (const t of this.timers) clearTimeout(t);
    this.timers = [];
  }
}

/**
 * The reaction that fits what a completion earned, biggest first:
 * level-up, then a badge, then finishing the course, then the lesson.
 */
export function reactionForAward(award: {
  leveledUp?: boolean;
  badges?: readonly unknown[];
  courseCompleted?: boolean;
}): SfAvatarReaction {
  if (award.leveledUp) return 'level';
  if (award.badges?.length) return 'badge';
  if (award.courseCompleted) return 'course';
  return 'lesson';
}
