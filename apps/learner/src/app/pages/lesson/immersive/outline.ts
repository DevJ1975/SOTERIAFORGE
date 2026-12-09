import type { ImmersiveLesson } from '@assurance/lms-core';

/** A place in a lesson: a scene and a beat in it (0-based). */
export interface Spot {
  scene: string;
  beat: number;
}

/**
 * The scenes and beats a learner steps through, in order (hidden scenes skipped). The
 * same walk as the apps' `LessonOutline`; the Rust core decides what each beat shows.
 */
export class LessonOutline {
  private readonly scenes: { id: string; beats: number }[];

  constructor(lesson: ImmersiveLesson) {
    this.scenes = lesson.scenes
      .filter((s) => !s.hidden)
      .map((s) => ({ id: s.id, beats: Math.max(s.beats?.length ?? 0, 1) }));
  }

  get first(): Spot | null {
    return this.scenes.length ? { scene: this.scenes[0].id, beat: 0 } : null;
  }

  get total(): number {
    return this.scenes.reduce((n, s) => n + s.beats, 0);
  }

  /** 1-based position, for the progress bar. */
  position(at: Spot): number {
    let n = 0;
    for (const s of this.scenes) {
      if (s.id === at.scene) return n + at.beat + 1;
      n += s.beats;
    }
    return 0;
  }

  after(at: Spot): Spot | null {
    const i = this.scenes.findIndex((s) => s.id === at.scene);
    if (i < 0) return this.first;
    if (at.beat + 1 < this.scenes[i].beats) return { scene: at.scene, beat: at.beat + 1 };
    return i + 1 < this.scenes.length ? { scene: this.scenes[i + 1].id, beat: 0 } : null;
  }

  before(at: Spot): Spot | null {
    const i = this.scenes.findIndex((s) => s.id === at.scene);
    if (i < 0) return null;
    if (at.beat > 0) return { scene: at.scene, beat: at.beat - 1 };
    return i > 0 ? { scene: this.scenes[i - 1].id, beat: this.scenes[i - 1].beats - 1 } : null;
  }
}
