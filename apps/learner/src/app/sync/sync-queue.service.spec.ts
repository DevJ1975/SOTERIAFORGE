import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { TestBed } from '@angular/core/testing';
import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { ASSURANCE_ENV, AuthService } from '@assurance/auth';
import { LearningApi } from '@assurance/lms-core';
import { webcrypto } from 'node:crypto';
import * as rules from './wasm/forge_sync_wasm.js';
import { FORGE_SYNC_RULES, SYNC_KEY_STORE, keyFrom } from './forge-sync';
import { SYNC_QUEUE_DB, SyncQueue, type SyncItem } from './sync-queue.service';
import { installFakeIndexedDb, uninstallFakeIndexedDb } from '../services/fake-indexed-db.testkit';

const wasm = readFileSync(
  join(__dirname, '../../../public/assets/forge-sync/forge_sync_wasm_bg.wasm'),
);
rules.initSync({ module: wasm });

const LESSON = '7b0c2f1e-9a51-4c7d-8a39-1f0e2d3c4b5a';
const OTHER = '0a1b2c3d-4e5f-4061-8728-394a5b6c7d8e';
const URL = 'https://api.test/api/sync/batch';
const flushMicrotasks = () => new Promise((r) => setTimeout(r, 0));

describe('SyncQueue', () => {
  const principal = signal<{ uid: string } | null>({ uid: 'u1' });
  const key = new Uint8Array(32).fill(7);
  const learning = { complete: jest.fn() };

  beforeAll(() => {
    if (!globalThis.crypto?.randomUUID) {
      Object.defineProperty(globalThis, 'crypto', { value: webcrypto, configurable: true });
    }
  });

  function setup(): { queue: SyncQueue; http: HttpTestingController } {
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: AuthService, useValue: { principal } },
        { provide: LearningApi, useValue: learning },
        { provide: ASSURANCE_ENV, useValue: { apiBaseUrl: 'https://api.test' } },
        { provide: FORGE_SYNC_RULES, useValue: async () => rules },
        { provide: SYNC_KEY_STORE, useValue: { key: async () => key } },
      ],
    });
    return { queue: TestBed.inject(SyncQueue), http: TestBed.inject(HttpTestingController) };
  }

  /** Lets the queue reach its POST, then answers it. */
  async function answer(
    http: HttpTestingController,
    respond: (items: SyncItem[]) => unknown,
    status = 200,
  ): Promise<SyncItem[]> {
    for (let i = 0; i < 10; i++) await flushMicrotasks();
    const req = http.expectOne(URL);
    const items = (req.request.body as { items: SyncItem[] }).items;
    if (status === 200) req.flush(respond(items));
    else req.flush({ detail: 'down' }, { status, statusText: 'x' });
    return items;
  }

  /** Runs the start-up effect (empty queue, nothing sent) so it can't race the test. */
  async function started(): Promise<void> {
    TestBed.tick();
    for (let i = 0; i < 10; i++) await flushMicrotasks();
  }

  const acceptAll = (items: SyncItem[]) => ({
    protocol: 1,
    results: items.map((i) => ({ id: i.id, status: 'accept' })),
  });

  beforeEach(() => {
    jest.useRealTimers();
    installFakeIndexedDb();
    principal.set({ uid: 'u1' });
    learning.complete.mockReset().mockResolvedValue({});
  });
  afterEach(() => uninstallFakeIndexedDb());

  it('stores items sealed, never in the clear', async () => {
    const { queue } = setup();
    await queue.enqueue('progress', LESSON, { percent: 40 });
    expect(queue.pendingCount()).toBe(1);

    const stored = await new Promise<unknown[]>((resolve) => {
      const open = indexedDB.open(SYNC_QUEUE_DB, 1);
      open.onsuccess = () => {
        const req = open.result.transaction('items', 'readonly').objectStore('items').getAll();
        req.onsuccess = () => resolve(req.result as unknown[]);
      };
    });
    const text = JSON.stringify(stored);
    expect(text).toContain('fs1.');
    expect(text).not.toContain(LESSON);
  });

  it('sends a compacted batch and clears what the server answered', async () => {
    const { queue, http } = setup();
    await started();
    await queue.enqueue('progress', LESSON, { percent: 40 });
    await queue.enqueue('progress', LESSON, { percent: 80 });
    await queue.enqueue('completion', OTHER);

    const flushing = queue.flush();
    const sent = await answer(http, acceptAll);
    await flushing;
    expect(sent.map((i) => [i.kind, i.payload])).toEqual([
      ['progress', { percent: 80 }],
      ['completion', null],
    ]);
    expect(queue.pendingCount()).toBe(0);
  });

  it('keeps the queue while the API is unavailable (503) and retries later', async () => {
    const { queue, http } = setup();
    await started();
    await queue.enqueue('bookmark', LESSON, { position: 3 });
    const flushing = queue.flush();
    await answer(http, acceptAll, 503);
    await flushing;
    expect(queue.pendingCount()).toBe(1);
    http.verify();
  });

  it('sends completions one by one while the server has no forge_sync (503)', async () => {
    const { queue, http } = setup();
    await started();
    await queue.enqueue('completion', LESSON, { score: 90 });
    await queue.enqueue('bookmark', OTHER, { position: 3 });
    const flushing = queue.flush();
    await answer(http, acceptAll, 503);
    await flushing;
    expect(learning.complete).toHaveBeenCalledTimes(1);
    expect(learning.complete).toHaveBeenCalledWith(LESSON, 90);
    // The completion went through "Mark as complete"; the bookmark waits for the release.
    expect(queue.pending().map((i) => i.kind)).toEqual(['bookmark']);
    http.verify();
  });

  it('keeps a completion when the fallback is offline too', async () => {
    const { queue, http } = setup();
    await started();
    await queue.enqueue('completion', LESSON);
    learning.complete.mockRejectedValue(new HttpErrorResponse({ status: 0 }));
    const flushing = queue.flush();
    await answer(http, acceptAll, 503);
    await flushing;
    expect(queue.pendingCount()).toBe(1);
  });

  it('survives a reload, and only the same learner can open it', async () => {
    const first = setup();
    await first.queue.enqueue('completion', LESSON, { score: 90 });

    principal.set({ uid: 'u2' });
    const other = setup();
    TestBed.tick();
    await flushMicrotasks();
    await other.queue.flush();
    expect(other.queue.pendingCount()).toBe(0);
    other.http.expectNone(URL);

    principal.set({ uid: 'u1' });
    const back = setup();
    TestBed.tick();
    const sent = await answer(back.http, acceptAll);
    await back.queue.flush();
    expect(sent).toHaveLength(1);
    expect(sent[0]).toMatchObject({ kind: 'completion', lessonId: LESSON, payload: { score: 90 } });
    expect(back.queue.pendingCount()).toBe(0);
  });

  it('drops rejected and duplicate items too', async () => {
    const { queue, http } = setup();
    await started();
    await queue.enqueue('completion', LESSON);
    await queue.enqueue('progress', OTHER, { percent: 10 });
    const flushing = queue.flush();
    await answer(http, (items) => ({
      protocol: 1,
      results: [
        { id: items[0].id, status: 'duplicate' },
        { id: items[1].id, status: 'reject', code: 'notAllowed', message: 'no' },
      ],
    }));
    await flushing;
    expect(queue.pendingCount()).toBe(0);
  });

  it('does nothing when signed out', async () => {
    principal.set(null);
    const { queue } = setup();
    await expect(queue.enqueue('completion', LESSON)).resolves.toBeNull();
  });
});

describe('keyFrom', () => {
  it('makes a 32-byte key once and then reads it back', async () => {
    let saved: string | null = null;
    const load = async () => saved;
    const save = async (v: string) => {
      saved = v;
    };
    const a = await keyFrom(load, save);
    const b = await keyFrom(load, save);
    expect(a).toHaveLength(32);
    expect(Array.from(b)).toEqual(Array.from(a));
  });
});
