import { InjectionToken } from '@angular/core';
import init, * as wasm from './wasm/forge_deck_wasm.js';

/**
 * The Forge Immersive lesson rules (rust/forge-deck), compiled to WebAssembly. The Mac,
 * iPhone and iPad apps and the API run the same crate, so every player agrees on what
 * is on screen at each beat. Loaded only when a format 2 lesson opens.
 *
 * Regenerate after a change to the crate: `scripts/build-forge-deck-wasm.sh`.
 */
export interface LessonRules {
  /** Canonical format 2 JSON (a format 1 deck is upgraded); throws if invalid. */
  lessonNormalize(lesson: string): string;
  /** The beat plan as JSON; throws on an unknown scene or beat. */
  lessonPlan(lesson: string, sceneId: string, beatIndex: number): string;
}

/** Where the learner build serves the .wasm file (apps/learner/public/assets). */
export const FORGE_DECK_WASM_URL = 'assets/forge-deck/forge_deck_wasm_bg.wasm';

/** Loads the rules once; tests provide their own. */
export const LESSON_RULES = new InjectionToken<() => Promise<LessonRules>>('LESSON_RULES', {
  providedIn: 'root',
  factory: () => {
    let loading: Promise<LessonRules> | null = null;
    return () => (loading ??= init({ module_or_path: FORGE_DECK_WASM_URL }).then(() => wasm));
  },
});
