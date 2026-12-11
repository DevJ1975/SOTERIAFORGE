import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import {
  type EnvironmentProviders,
  Injector,
  inject,
  makeEnvironmentProviders,
} from '@angular/core';
import { ERROR_LOG_REPORTER, type TelemetrySink } from './observability';

/*
 * Uncaught app errors also go to Forge's own error log (backend/apps/errorlog), kept
 * per tenant: the request carries the signed-in member's token and tenant (added by
 * the app's Forge API interceptor), so the server files it under their organization.
 */

/** Sends uncaught app errors to the Forge error log (at most a few per page load). */
export class ForgeErrorLogReporter implements TelemetrySink {
  private sent = 0;
  private readonly seen = new Set<string>();

  constructor(
    private readonly injector: Injector,
    private readonly app: string,
    private readonly apiBaseUrl: string | null | undefined,
    private readonly maxEvents = 10,
  ) {}

  captureError(error: unknown): void {
    // API failures are already in the log, written by the server.
    if (error instanceof HttpErrorResponse) return;
    const base = this.apiBaseUrl;
    if (!base || this.sent >= this.maxEvents) return;
    const { errorType, message, stack } = describe(error);
    const key = `${errorType}:${message}`;
    if (this.seen.has(key)) return;
    this.seen.add(key);
    this.sent++;
    const body = {
      app: this.app,
      errorType,
      message: message.slice(0, 2000),
      stack: (stack ?? '').slice(0, 20000),
      path: globalThis.location?.pathname ?? '',
    };
    // Resolved on use: HttpClient can't be injected while the ErrorHandler is created.
    this.injector
      .get(HttpClient)
      .post(`${base.replace(/\/+$/, '')}/api/errors/report`, body)
      .subscribe({ error: () => undefined });
  }

  captureEvent(): void {
    // Events aren't errors; the log only keeps errors.
  }
}

function describe(error: unknown): { errorType: string; message: string; stack?: string } {
  const inner = (error as { rejection?: unknown })?.rejection ?? error; // unhandled promise
  if (inner instanceof Error) {
    return { errorType: inner.name || 'Error', message: inner.message, stack: inner.stack };
  }
  const message = typeof inner === 'string' ? inner : safeJson(inner);
  return { errorType: 'Error', message };
}

function safeJson(value: unknown): string {
  try {
    return JSON.stringify(value) ?? String(value);
  } catch {
    return String(value);
  }
}

/** Keep this app's crashes in the tenant's error log (next to Sentry, when set). */
export function provideForgeErrorLog(
  app: string,
  apiBaseUrl: string | null | undefined,
): EnvironmentProviders {
  return makeEnvironmentProviders([
    {
      provide: ERROR_LOG_REPORTER,
      useFactory: () => new ForgeErrorLogReporter(inject(Injector), app, apiBaseUrl),
    },
  ]);
}
