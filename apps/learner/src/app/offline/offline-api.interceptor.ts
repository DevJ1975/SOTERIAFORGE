import { Injectable, inject } from '@angular/core';
import {
  HttpErrorResponse,
  HttpHeaders,
  type HttpInterceptorFn,
  HttpResponse,
  type HttpRequest,
} from '@angular/common/http';
import { ASSURANCE_ENV, AuthService, forgeApiUrl } from '@assurance/auth';
import { IndexedDbStore } from '@assurance/shared';
import { catchError, from, of, switchMap, tap, throwError } from 'rxjs';
import { OfflineCourses } from './offline-courses.service';

/** The learner pages the app keeps so a saved course opens with no connection. */
const KEPT_PAGES = [
  /^\/api\/courses$/,
  /^\/api\/course-folders$/,
  /^\/api\/enrollments\/me$/,
  /^\/api\/courses\/[0-9a-f-]{36}$/i,
  /^\/api\/courses\/[0-9a-f-]{36}\/offline$/i,
  /^\/api\/lessons\/[0-9a-f-]{36}$/i,
  /^\/api\/builder\/lessons\/[0-9a-f-]{36}\/published$/i,
  /^\/api\/builder\/lessons\/[0-9a-f-]{36}\/answers$/i,
];
const ASSET_URL = /^\/api\/assets\/([0-9a-f-]{36})\/url$/i;

/** IndexedDB database of kept pages. Deleted on sign-out (auth.service, FIX-10). */
export const SNAPSHOT_DB = 'assurance.offline-courses';

/**
 * The last answer the API gave this learner for each kept page. They hold the learner's
 * progress, so they are stored per learner and company and wiped on sign-out.
 */
@Injectable({ providedIn: 'root' })
export class OfflineSnapshots {
  private readonly store = new IndexedDbStore<unknown>(SNAPSHOT_DB, 'pages');

  get(key: string): Promise<unknown> {
    return this.store.get(key).catch(() => undefined);
  }

  put(key: string, body: unknown): Promise<void> {
    return this.store.put(key, body).catch(() => undefined);
  }

  clear(): Promise<void> {
    return this.store.clear().catch(() => undefined);
  }
}

function pathOf(req: HttpRequest<unknown>, base: string): string | null {
  const root = forgeApiUrl(base, '');
  if (!req.url.startsWith(root)) return null;
  const path = req.url.slice(root.length).split('?')[0];
  return path.startsWith('/') ? path : `/${path}`;
}

function unreachable(error: unknown): boolean {
  return (
    error instanceof HttpErrorResponse &&
    (error.status === 0 || error.status === 504 || error.status === 503)
  );
}

/**
 * Offline support for the learner app's API calls:
 *
 * - `GET /api/assets/{id}/url` answers with the copy saved on the device (an object URL)
 *   when there is one, online or not, so videos, pictures and narration of a saved
 *   course never stream again.
 * - Learner pages (course, lesson, slide deck...) are kept after each successful read and
 *   served from the device when the API can't be reached.
 *
 * Runs before `forgeApiInterceptor`, so it also covers a failed token refresh offline.
 */
export const offlineApiInterceptor: HttpInterceptorFn = (req, next) => {
  const base = inject(ASSURANCE_ENV).apiBaseUrl;
  if (req.method !== 'GET' || !base) return next(req);
  const path = pathOf(req, base);
  if (!path) return next(req);

  const offline = inject(OfflineCourses);
  const asset = ASSET_URL.exec(path);
  if (asset) {
    if (req.params.has('variant') || req.url.includes('variant=')) return next(req);
    return from(offline.objectUrl(asset[1])).pipe(
      switchMap((url) =>
        url ? of(new HttpResponse({ status: 200, body: { url, expiresIn: 86_400 } })) : next(req),
      ),
    );
  }

  if (!KEPT_PAGES.some((page) => page.test(path))) return next(req);
  const uid = inject(AuthService).uid();
  const tenantId = offline.tenantId();
  if (!uid || !tenantId) return next(req);
  const snapshots = inject(OfflineSnapshots);
  const key = `${uid}|${tenantId}|${path}`;

  return next(req).pipe(
    tap((event) => {
      if (event instanceof HttpResponse && event.ok && event.body !== null) {
        void snapshots.put(key, event.body);
      }
    }),
    catchError((error: unknown) => {
      if (!unreachable(error)) return throwError(() => error);
      return from(snapshots.get(key)).pipe(
        switchMap((body) =>
          body === undefined
            ? throwError(() => error)
            : of(
                new HttpResponse({
                  status: 200,
                  body,
                  url: req.url,
                  headers: new HttpHeaders({ 'X-Forge-Offline': '1' }),
                }),
              ),
        ),
      );
    }),
  );
};
