import { TestBed } from '@angular/core/testing';
import { HttpErrorResponse, HttpResponse } from '@angular/common/http';
import { signal } from '@angular/core';
import { AuthService, TenantService } from '@assurance/auth';
import { BuilderApi, LearningApi, type ApiCourseOffline } from '@assurance/lms-core';
import { of, throwError } from 'rxjs';
import { installFakeIndexedDb, uninstallFakeIndexedDb } from '../services/fake-indexed-db.testkit';
import type { MediaStore } from './media-store';
import { OPEN_MEDIA_STORE, OfflineCourses } from './offline-courses.service';

const A1 = '11111111-1111-4111-8111-111111111111';
const A2 = '22222222-2222-4222-8222-222222222222';
const A3 = '33333333-3333-4333-8333-333333333333';
const MB = 1024 ** 2;

function report(assets: Array<[string, number]>, extra: Partial<ApiCourseOffline> = {}) {
  return {
    courseId: 'c1',
    title: 'Forklift',
    status: 'published',
    offlineReady: true,
    lessonCount: 1,
    fullLessons: 1,
    partialLessons: 0,
    onlineLessons: 0,
    answersNeedConnection: false,
    fileCount: assets.length,
    totalBytes: assets.reduce((s, [, n]) => s + n, 0),
    lessons: [
      {
        lessonId: 'l1',
        title: 'Slides',
        contentType: 'slides',
        availability: 'full',
        reasons: [],
        answersNeedConnection: false,
        assetRefs: assets.map(([id]) => `asset:${id}`),
      },
    ],
    assets: assets.map(([id, size]) => ({ ref: `asset:${id}`, size, contentType: 'video/mp4' })),
    ...extra,
  } as ApiCourseOffline;
}

class MemoryMedia implements MediaStore {
  readonly files = new Map<string, Blob>();
  async put(key: string, blob: Blob) {
    this.files.set(key, blob);
  }
  async get(key: string) {
    return this.files.get(key) ?? null;
  }
  async delete(key: string) {
    this.files.delete(key);
  }
}

async function settle(service: OfflineCourses, _courseId = 'c1'): Promise<void> {
  await new Promise((r) => setTimeout(r, 0));
  await service.settled();
}

describe('OfflineCourses', () => {
  let media: MemoryMedia;
  let tenant: ReturnType<typeof signal<string | null>>;
  const api = {
    courseOffline: jest.fn(),
    course: jest.fn(async () => ({})),
    lesson: jest.fn(async () => ({})),
    myEnrollments: jest.fn(),
    assetFile: jest.fn(),
  };
  const builder = { published: jest.fn(async () => ({})), answers: jest.fn(async () => []) };

  function make(): OfflineCourses {
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        { provide: LearningApi, useValue: api },
        { provide: BuilderApi, useValue: builder },
        { provide: AuthService, useValue: { claims: () => null, uid: () => 'u1' } },
        { provide: TenantService, useValue: { tenantId: () => tenant() } },
        { provide: OPEN_MEDIA_STORE, useValue: async () => media },
      ],
    });
    return TestBed.inject(OfflineCourses);
  }

  beforeEach(() => {
    installFakeIndexedDb();
    jest.clearAllMocks();
    media = new MemoryMedia();
    tenant = signal<string | null>('acme');
    api.assetFile.mockImplementation((id: string) =>
      of(new HttpResponse({ body: new Blob([`file ${id}`], { type: 'video/mp4' }) })),
    );
    URL.createObjectURL = jest.fn((b: Blob) => `blob:${b.size}`) as typeof URL.createObjectURL;
    URL.revokeObjectURL = jest.fn();
  });

  afterEach(() => {
    uninstallFakeIndexedDb();
    delete (navigator as { storage?: unknown }).storage;
  });

  it('downloads a course once, keeps its pages and serves files from the device', async () => {
    api.courseOffline.mockResolvedValue(
      report([
        [A1, 10],
        [A2, 20],
      ]),
    );
    const service = make();
    service.prepare('c1');
    await settle(service);

    expect(service.state('c1')).toMatchObject({
      phase: 'saved',
      doneFiles: 2,
      totalFiles: 2,
      totalBytes: 30,
    });
    expect(api.assetFile).toHaveBeenCalledTimes(2);
    expect(api.course).toHaveBeenCalledWith('c1');
    expect(api.lesson).toHaveBeenCalledWith('l1');
    expect(builder.published).toHaveBeenCalledWith('l1');
    expect(media.files.size).toBe(2);
    expect(service.saved()['c1'].complete).toBe(true);
    expect(await service.objectUrl(A1)).toMatch(/^blob:/);

    // Opened again: nothing downloads twice.
    service.prepare('c1');
    await settle(service);
    expect(api.assetFile).toHaveBeenCalledTimes(2);
  });

  it('downloads a file again when the server re-processed it (new size)', async () => {
    api.courseOffline.mockResolvedValueOnce(report([[A1, 10]]));
    const service = make();
    service.prepare('c1');
    await settle(service);
    api.courseOffline.mockResolvedValueOnce(report([[A1, 8]]));
    service.prepare('c1');
    await settle(service);
    expect(api.assetFile).toHaveBeenCalledTimes(2);
  });

  it('deletes files the course no longer uses', async () => {
    api.courseOffline.mockResolvedValueOnce(
      report([
        [A1, 10],
        [A2, 20],
      ]),
    );
    const service = make();
    service.prepare('c1');
    await settle(service);
    api.courseOffline.mockResolvedValueOnce(
      report([
        [A2, 20],
        [A3, 5],
      ]),
    );
    service.prepare('c1');
    await settle(service);
    expect([...media.files.keys()].some((k) => k.endsWith(A1))).toBe(false);
    expect(await service.objectUrl(A1)).toBeNull();
    expect(await service.objectUrl(A3)).not.toBeNull();
  });

  it('never serves another company its files, and drops them when another company uses the device', async () => {
    api.courseOffline.mockResolvedValue(report([[A1, 10]]));
    const service = make();
    service.prepare('c1');
    await settle(service);
    tenant.set('globex');
    expect(await service.objectUrl(A1)).toBeNull();

    api.courseOffline.mockResolvedValue(report([[A2, 10]], { courseId: 'c9' }));
    service.prepare('c9');
    await settle(service, 'c9');
    expect([...media.files.keys()].every((k) => k.includes('/globex/'))).toBe(true);
  });

  it('pauses with no connection and says so', async () => {
    api.courseOffline.mockResolvedValue(report([[A1, 10]]));
    api.assetFile.mockReturnValue(throwError(() => new HttpErrorResponse({ status: 0 })));
    const service = make();
    service.prepare('c1');
    await settle(service);
    expect(service.state('c1').phase).toBe('waiting');
    expect(service.saved()['c1'].complete).toBe(false);
  });

  it('refuses when the device has no room, after dropping older courses', async () => {
    Object.defineProperty(navigator, 'storage', {
      configurable: true,
      value: { estimate: async () => ({ quota: 400 * MB, usage: 0 }), persist: async () => true },
    });
    const service = make();
    api.courseOffline.mockResolvedValueOnce(report([[A1, 120 * MB]], { courseId: 'old' }));
    service.prepare('old');
    await settle(service, 'old');
    expect(service.state('old').phase).toBe('saved');

    // 100 MB doesn't fit next to "old" in a 200 MB budget: "old" goes, then it fits.
    api.courseOffline.mockResolvedValueOnce(report([[A2, 100 * MB]]));
    service.prepare('c1');
    await settle(service);
    expect(service.state('c1').phase).toBe('saved');
    expect(service.saved()['old']).toBeUndefined();

    // 250 MB never fits.
    api.courseOffline.mockResolvedValueOnce(report([[A3, 250 * MB]], { courseId: 'big' }));
    service.prepare('big');
    await settle(service, 'big');
    expect(service.state('big').phase).toBe('no-space');
  });

  it('saves assigned courses that are not finished', async () => {
    api.myEnrollments.mockResolvedValue([
      { courseId: 'c1', assigned: true, completedAt: null },
      { courseId: 'done', assigned: true, completedAt: '2026-12-01T00:00:00Z' },
      { courseId: 'mine', assigned: false, completedAt: null },
    ]);
    api.courseOffline.mockResolvedValue(report([]));
    const service = make();
    await service.autoSave();
    await settle(service);
    expect(api.courseOffline).toHaveBeenCalledTimes(1);
    expect(api.courseOffline).toHaveBeenCalledWith('c1');
  });

  it('removes a course from the device', async () => {
    api.courseOffline.mockResolvedValue(report([[A1, 10]]));
    const service = make();
    service.prepare('c1');
    await settle(service);
    await service.remove('c1');
    expect(media.files.size).toBe(0);
    expect(service.saved()['c1']).toBeUndefined();
    expect(service.state('c1').phase).toBe('idle');
  });
});
