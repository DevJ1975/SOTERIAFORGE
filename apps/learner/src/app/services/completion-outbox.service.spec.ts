import { TestBed } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { signal } from '@angular/core';
import { AuthService } from '@assurance/auth';
import { LearningApi } from '@assurance/lms-core';
import { SyncQueue, type SyncItem } from '../sync/sync-queue.service';
import { CompletionOutbox } from './completion-outbox.service';
import { installFakeIndexedDb, uninstallFakeIndexedDb } from './fake-indexed-db.testkit';

const done = { progressPct: 50, completed: false, firstCompletion: true };
const offline = () => new HttpErrorResponse({ status: 0 });
const status = (s: number) => new HttpErrorResponse({ status: s });
const flushMicrotasks = () => new Promise((r) => setTimeout(r, 0));

describe('CompletionOutbox', () => {
  const principal = signal<{ uid: string } | null>({ uid: 'u1' });
  const api = { complete: jest.fn() };
  // By default the sync queue can't seal (as when WebAssembly is blocked), so these
  // tests cover the outbox's own store; the sync-queue path is tested below.
  const syncPending = signal<SyncItem[]>([]);
  const sync = { pending: syncPending, enqueue: jest.fn() };

  function setup(): CompletionOutbox {
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        { provide: LearningApi, useValue: api },
        { provide: AuthService, useValue: { principal } },
        { provide: SyncQueue, useValue: sync },
      ],
    });
    return TestBed.inject(CompletionOutbox);
  }

  beforeEach(() => {
    installFakeIndexedDb();
    principal.set({ uid: 'u1' });
    api.complete.mockReset();
    syncPending.set([]);
    sync.enqueue.mockReset().mockRejectedValue(new Error('no WebAssembly'));
  });
  afterEach(() => uninstallFakeIndexedDb());

  it('returns the completion when the API answers', async () => {
    api.complete.mockResolvedValue(done);
    const outbox = setup();
    await expect(outbox.complete('l1')).resolves.toEqual(done);
    expect(outbox.pendingCount()).toBe(0);
  });

  it('queues the completion when the API is unreachable, once per lesson', async () => {
    api.complete.mockRejectedValue(offline());
    const outbox = setup();
    await expect(outbox.complete('l1')).resolves.toBe('queued');
    await expect(outbox.complete('l1')).resolves.toBe('queued');
    expect(outbox.pendingCount()).toBe(1);
    expect(outbox.isQueued('l1')).toBe(true);
  });

  it.each([403, 409, 500])('does not queue a %s, it rejects as before', async (code) => {
    api.complete.mockRejectedValue(status(code));
    const outbox = setup();
    await expect(outbox.complete('l1')).rejects.toBeInstanceOf(HttpErrorResponse);
    expect(outbox.pendingCount()).toBe(0);
  });

  it('does not queue when nobody is signed in', async () => {
    principal.set(null);
    api.complete.mockRejectedValue(offline());
    const outbox = setup();
    await expect(outbox.complete('l1')).rejects.toBeInstanceOf(HttpErrorResponse);
  });

  it('survives a reload and sends the queue when the app starts', async () => {
    api.complete.mockRejectedValue(offline());
    await setup().complete('l1');

    api.complete.mockReset().mockResolvedValue(done);
    const reloaded = setup();
    TestBed.tick(); // runs the start-up effect
    await reloaded.flush();
    expect(api.complete).toHaveBeenCalledWith('l1');
    expect(reloaded.pendingCount()).toBe(0);

    const again = setup();
    await again.flush();
    expect(again.pendingCount()).toBe(0); // deleted from IndexedDB too
  });

  it('sends on the browser online event', async () => {
    api.complete.mockRejectedValue(offline());
    const outbox = setup();
    await outbox.complete('l1');

    api.complete.mockReset().mockResolvedValue(done);
    window.dispatchEvent(new Event('online'));
    await flushMicrotasks();
    await outbox.flush();
    expect(api.complete).toHaveBeenCalledWith('l1');
    expect(outbox.pendingCount()).toBe(0);
  });

  it('keeps entries while still offline or on a 5xx, drops them on a 4xx', async () => {
    api.complete.mockRejectedValue(offline());
    const outbox = setup();
    await outbox.complete('a');
    await outbox.complete('b');
    await outbox.complete('c');

    api.complete.mockReset().mockRejectedValue(offline());
    await outbox.flush();
    expect(outbox.pendingCount()).toBe(3);
    expect(api.complete).toHaveBeenCalledTimes(1); // stops at the first unreachable send

    api.complete
      .mockReset()
      .mockRejectedValueOnce(status(500))
      .mockRejectedValueOnce(status(409))
      .mockResolvedValueOnce(done);
    await outbox.flush();
    expect(outbox.pending().map((i) => i.lessonId)).toEqual(['a']);
  });

  it("never sends or counts another learner's completions", async () => {
    api.complete.mockRejectedValue(offline());
    const outbox = setup();
    await outbox.complete('l1');

    principal.set({ uid: 'u2' });
    api.complete.mockReset().mockResolvedValue(done);
    await outbox.flush();
    expect(api.complete).not.toHaveBeenCalled();
    expect(outbox.pendingCount()).toBe(0);

    principal.set({ uid: 'u1' });
    expect(outbox.pendingCount()).toBe(1);
    await outbox.flush();
    expect(api.complete).toHaveBeenCalledWith('l1');
    expect(outbox.pendingCount()).toBe(0);
  });

  it('keeps working in memory without IndexedDB', async () => {
    uninstallFakeIndexedDb();
    api.complete.mockRejectedValue(offline());
    const outbox = setup();
    await expect(outbox.complete('l1')).resolves.toBe('queued');
    expect(outbox.pendingCount()).toBe(1);
  });

  describe('with the offline sync queue', () => {
    it('queues an offline completion in the sync queue, not the outbox', async () => {
      api.complete.mockRejectedValue(offline());
      sync.enqueue.mockImplementation(async (kind: string, lessonId: string) => {
        const item = { id: 'i1', kind, lessonId, recordedAt: 1, payload: null } as SyncItem;
        syncPending.update((all) => [...all, item]);
        return item;
      });
      const outbox = setup();
      await expect(outbox.complete('l1')).resolves.toBe('queued');
      await expect(outbox.complete('l1')).resolves.toBe('queued');
      expect(sync.enqueue).toHaveBeenCalledTimes(1);
      expect(sync.enqueue).toHaveBeenCalledWith('completion', 'l1');
      expect(outbox.pending()).toEqual([]); // nothing in the legacy store
      expect(outbox.isQueued('l1')).toBe(true);
      expect(outbox.pendingCount()).toBe(1);
    });

    it('falls back to the outbox when the sync queue has no learner', async () => {
      api.complete.mockRejectedValue(offline());
      sync.enqueue.mockResolvedValue(null);
      const outbox = setup();
      await expect(outbox.complete('l1')).resolves.toBe('queued');
      expect(outbox.pending().map((i) => i.lessonId)).toEqual(['l1']);
    });
  });
});
