import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ASSURANCE_ENV, AuthService } from '@assurance/auth';
import { firstValueFrom } from 'rxjs';
import { installFakeIndexedDb, uninstallFakeIndexedDb } from '../services/fake-indexed-db.testkit';
import { OfflineSnapshots, offlineApiInterceptor } from './offline-api.interceptor';
import { OfflineCourses } from './offline-courses.service';

const BASE = 'https://api.example.test';
const ASSET = '11111111-1111-4111-8111-111111111111';
const COURSE = '22222222-2222-4222-8222-222222222222';

describe('offlineApiInterceptor', () => {
  let http: HttpClient;
  let backend: HttpTestingController;
  const offline = { objectUrl: jest.fn(), tenantId: jest.fn(() => 'acme') };

  beforeEach(() => {
    installFakeIndexedDb();
    jest.clearAllMocks();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([offlineApiInterceptor])),
        provideHttpClientTesting(),
        { provide: ASSURANCE_ENV, useValue: { apiBaseUrl: BASE } },
        { provide: AuthService, useValue: { uid: () => 'u1' } },
        { provide: OfflineCourses, useValue: offline },
      ],
    });
    http = TestBed.inject(HttpClient);
    backend = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    backend.verify();
    uninstallFakeIndexedDb();
  });

  async function tick(): Promise<void> {
    for (let i = 0; i < 5; i++) await new Promise((r) => setTimeout(r, 0));
  }

  it('answers an asset URL with the copy saved on the device', async () => {
    offline.objectUrl.mockResolvedValue('blob:local');
    const body = await firstValueFrom(http.get<{ url: string }>(`${BASE}/api/assets/${ASSET}/url`));
    expect(body.url).toBe('blob:local');
    backend.expectNone(`${BASE}/api/assets/${ASSET}/url`);
  });

  it('asks the API when the file is not saved, and for preview pictures', async () => {
    offline.objectUrl.mockResolvedValue(null);
    const plain = firstValueFrom(http.get<{ url: string }>(`${BASE}/api/assets/${ASSET}/url`));
    await tick();
    backend.expectOne(`${BASE}/api/assets/${ASSET}/url`).flush({ url: 'https://s3/x' });
    expect((await plain).url).toBe('https://s3/x');

    const poster = firstValueFrom(
      http.get<{ url: string }>(`${BASE}/api/assets/${ASSET}/url`, {
        params: { variant: 'poster' },
      }),
    );
    backend.expectOne(`${BASE}/api/assets/${ASSET}/url?variant=poster`).flush({ url: 'p' });
    expect((await poster).url).toBe('p');
    expect(offline.objectUrl).toHaveBeenCalledTimes(1);
  });

  it('keeps a course page and serves it when the API cannot be reached', async () => {
    const url = `${BASE}/api/courses/${COURSE}`;
    const first = firstValueFrom(http.get(url));
    backend.expectOne(url).flush({ id: COURSE, title: 'Forklift' });
    expect(await first).toEqual({ id: COURSE, title: 'Forklift' });
    await tick();

    const again = firstValueFrom(http.get(url));
    backend.expectOne(url).error(new ProgressEvent('error'), { status: 0 });
    expect(await again).toEqual({ id: COURSE, title: 'Forklift' });
  });

  it('passes real API errors through and does not keep other pages', async () => {
    const url = `${BASE}/api/courses/${COURSE}`;
    const denied = firstValueFrom(http.get(url));
    backend.expectOne(url).flush({ detail: 'no' }, { status: 403, statusText: 'Forbidden' });
    await expect(denied).rejects.toMatchObject({ status: 403 });

    const other = `${BASE}/api/me/profile`;
    const read = firstValueFrom(http.get(other));
    backend.expectOne(other).flush({ name: 'x' });
    await read;
    await tick();
    const snapshots = TestBed.inject(OfflineSnapshots);
    expect(await snapshots.get('u1|acme|/api/me/profile')).toBeUndefined();
  });

  it('forgets everything kept on sign-out', async () => {
    const snapshots = TestBed.inject(OfflineSnapshots);
    await snapshots.put('u1|acme|/api/courses', [{ id: COURSE }]);
    await snapshots.clear();
    expect(await snapshots.get('u1|acme|/api/courses')).toBeUndefined();
  });
});
