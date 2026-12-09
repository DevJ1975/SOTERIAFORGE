/* tslint:disable */
/* eslint-disable */

/**
 * The publish checklist as a JSON array (`severity`, `code`, `message`, `slideId`, `blockId`).
 */
export function check(deck: string, context: string): string;

/**
 * The deck format this build reads and writes.
 */
export function formatVersion(): number;

/**
 * Grade an answer (JSON array of choice ids) to a question, for the editor's preview.
 */
export function grade(deck: string, block_id: string, choice_ids: string): string;

/**
 * Grade a finished run of an activity, exactly as the server does, as JSON.
 */
export function gradeActivity(config: string, responses: string): string;

/**
 * Grade a quiz attempt exactly as the server does, as JSON (`earnedPoints`,
 * `totalPoints`, `scorePct`, `passed`, `perQuestion`). `questions` must include the
 * answer key, so call this in the editor, or on a device that was given the key.
 */
export function gradeQuiz(questions: string, responses: string, pass_threshold: number): string;

/**
 * Canonical JSON of a valid scene kit; throws on an invalid one.
 */
export function kitNormalize(kit: string): string;

/**
 * The deck as learners receive it (no right answers, notes or hidden slides), as JSON.
 */
export function learner(deck: string): string;

/**
 * An activity as learners receive it (no answer key for sort boards and inspections).
 */
export function learnerActivity(config: string): string;

/**
 * Apply a JSON array of edit ops, all or nothing: JSON `{lesson, changedSceneIds}`.
 */
export function lessonApplyOps(lesson: string, ops: string): string;

/**
 * Anchor and camera problems against a JSON array of kits, as a JSON array.
 */
export function lessonCheckKits(lesson: string, kits: string): string;

/**
 * The Forge Immersive lesson format this build writes.
 */
export function lessonFormatVersion(): number;

/**
 * The lesson as learners receive it, as JSON.
 */
export function lessonLearner(lesson: string): string;

/**
 * Canonical format 2 JSON of a lesson (a format 1 deck is upgraded); throws if invalid.
 */
export function lessonNormalize(lesson: string): string;

/**
 * What is on screen at one beat of one scene, as JSON.
 */
export function lessonPlan(lesson: string, scene_id: string, beat_index: number): string;

/**
 * Canonical JSON of a valid deck; throws on an invalid one.
 */
export function normalize(deck: string): string;

/**
 * Whether one response answers one question correctly (a knowledge check).
 */
export function quizAnswerCorrect(question: string, response: string): boolean;

/**
 * Counts and estimated length, as JSON.
 */
export function stats(deck: string): string;

/**
 * The narration voice catalog as JSON, for the voice picker.
 */
export function voices(): string;

export type InitInput = RequestInfo | URL | Response | BufferSource | WebAssembly.Module;

export interface InitOutput {
    readonly memory: WebAssembly.Memory;
    readonly check: (a: number, b: number, c: number, d: number) => [number, number, number, number];
    readonly formatVersion: () => number;
    readonly grade: (a: number, b: number, c: number, d: number, e: number, f: number) => [number, number, number, number];
    readonly gradeActivity: (a: number, b: number, c: number, d: number) => [number, number, number, number];
    readonly gradeQuiz: (a: number, b: number, c: number, d: number, e: number) => [number, number, number, number];
    readonly kitNormalize: (a: number, b: number) => [number, number, number, number];
    readonly learner: (a: number, b: number) => [number, number, number, number];
    readonly learnerActivity: (a: number, b: number) => [number, number, number, number];
    readonly lessonApplyOps: (a: number, b: number, c: number, d: number) => [number, number, number, number];
    readonly lessonCheckKits: (a: number, b: number, c: number, d: number) => [number, number, number, number];
    readonly lessonFormatVersion: () => number;
    readonly lessonLearner: (a: number, b: number) => [number, number, number, number];
    readonly lessonNormalize: (a: number, b: number) => [number, number, number, number];
    readonly lessonPlan: (a: number, b: number, c: number, d: number, e: number) => [number, number, number, number];
    readonly normalize: (a: number, b: number) => [number, number, number, number];
    readonly quizAnswerCorrect: (a: number, b: number, c: number, d: number) => [number, number, number];
    readonly stats: (a: number, b: number) => [number, number, number, number];
    readonly voices: () => [number, number];
    readonly __wbindgen_externrefs: WebAssembly.Table;
    readonly __wbindgen_malloc: (a: number, b: number) => number;
    readonly __wbindgen_realloc: (a: number, b: number, c: number, d: number) => number;
    readonly __wbindgen_free: (a: number, b: number, c: number) => void;
    readonly __externref_table_dealloc: (a: number) => void;
    readonly __wbindgen_start: () => void;
}

export type SyncInitInput = BufferSource | WebAssembly.Module;

/**
 * Instantiates the given `module`, which can either be bytes or
 * a precompiled `WebAssembly.Module`.
 *
 * @param {{ module: SyncInitInput }} module - Passing `SyncInitInput` directly is deprecated.
 *
 * @returns {InitOutput}
 */
export function initSync(module: { module: SyncInitInput } | SyncInitInput): InitOutput;

/**
 * If `module_or_path` is {RequestInfo} or {URL}, makes a request and
 * for everything else, calls `WebAssembly.instantiate` directly.
 *
 * @param {{ module_or_path: InitInput | Promise<InitInput> }} module_or_path - Passing `InitInput` directly is deprecated.
 *
 * @returns {Promise<InitOutput>}
 */
export default function __wbg_init (module_or_path?: { module_or_path: InitInput | Promise<InitInput> } | InitInput | Promise<InitInput>): Promise<InitOutput>;
