/* tslint:disable */
/* eslint-disable */

/**
 * The queue with, per lesson, only the earliest completion, the furthest progress and
 * the latest bookmark. Throws on a malformed queue.
 */
export function compact(items: string): string;

/**
 * Open an item sealed for this learner with this key. Throws if it can't be opened.
 */
export function open(key: Uint8Array | number[], uid: string, envelope: string): string;

/**
 * What the server would decide for a batch (for tests and diagnostics on the device).
 */
export function planBatch(batch: string): string;

/**
 * The queue item format this build reads and writes.
 */
export function protocolVersion(): number;

/**
 * Milliseconds to wait before retry number `attempt` (1 = first retry).
 */
export function retryDelayMs(attempt: number): number;

/**
 * Seal one queued item for a learner: `fs1.` + base64url(nonce ‖ AES-256-GCM).
 * `key` is 32 bytes from the Keychain, `nonce` 12 fresh random bytes.
 */
export function seal(key: Uint8Array | number[], nonce: Uint8Array | number[], uid: string, plaintext: string): string;

export type InitInput = RequestInfo | URL | Response | BufferSource | WebAssembly.Module;

export interface InitOutput {
    readonly memory: WebAssembly.Memory;
    readonly compact: (a: number, b: number) => [number, number, number, number];
    readonly open: (a: number, b: number, c: number, d: number, e: number, f: number) => [number, number, number, number];
    readonly planBatch: (a: number, b: number) => [number, number, number, number];
    readonly protocolVersion: () => number;
    readonly retryDelayMs: (a: number) => number;
    readonly seal: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number) => [number, number, number, number];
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
