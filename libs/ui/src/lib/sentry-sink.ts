import { type Provider } from '@angular/core';
import { TELEMETRY_SINK, type TelemetrySink } from './observability';

/**
 * A dependency-free Sentry sink: posts errors to the project's envelope endpoint.
 * The DSN is public by design (it can only submit events). No user, email, cookie
 * or query string is sent (FERPA): only the error, the page path and the release.
 */
export interface SentrySinkOptions {
  /** e.g. https://<publicKey>@o123.ingest.us.sentry.io/456 */
  readonly dsn: string;
  /** e.g. staging, production. */
  readonly environment?: string;
  /** App name, sent as a tag so one Sentry project can hold every app. */
  readonly app: string;
  /** Stop after this many events per page load, so an error loop can't flood the quota. */
  readonly maxEvents?: number;
}

interface ParsedDsn {
  readonly endpoint: string;
  readonly dsn: string;
}

export function parseSentryDsn(dsn: string): ParsedDsn | null {
  try {
    const url = new URL(dsn);
    const projectId = url.pathname.replace(/^\/+|\/+$/g, '');
    if (url.protocol !== 'https:' || !url.username || !/^\d+$/.test(projectId)) return null;
    const endpoint =
      `https://${url.host}/api/${projectId}/envelope/` +
      `?sentry_version=7&sentry_key=${encodeURIComponent(url.username)}`;
    return { endpoint, dsn };
  } catch {
    return null;
  }
}

function describe(error: unknown): { type: string; value: string; stack?: string } {
  if (error instanceof Error) {
    return { type: error.name || 'Error', value: error.message, stack: error.stack };
  }
  return { type: 'Error', value: typeof error === 'string' ? error : JSON.stringify(error) };
}

function eventId(): string {
  const bytes = new Uint8Array(16);
  globalThis.crypto.getRandomValues(bytes);
  return Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
}

export class SentryTelemetrySink implements TelemetrySink {
  private readonly target: ParsedDsn | null;
  private sent = 0;
  private readonly seen = new Set<string>();

  constructor(
    private readonly options: SentrySinkOptions,
    private readonly post: (url: string, body: string) => void = (url, body) => {
      void fetch(url, {
        method: 'POST',
        body,
        keepalive: true,
        // text/plain keeps it a simple request (no CORS preflight); Sentry accepts it.
        headers: { 'Content-Type': 'text/plain;charset=UTF-8' },
        credentials: 'omit',
      }).catch(() => undefined);
    },
  ) {
    this.target = parseSentryDsn(options.dsn);
  }

  captureError(error: unknown, context?: Record<string, unknown>): void {
    if (!this.target || this.sent >= (this.options.maxEvents ?? 20)) return;
    const { type, value, stack } = describe(error);
    const key = `${type}:${value}`;
    if (this.seen.has(key)) return;
    this.seen.add(key);
    this.sent++;

    const id = eventId();
    const path = globalThis.location ? globalThis.location.pathname : undefined;
    const event = {
      event_id: id,
      timestamp: Date.now() / 1000,
      platform: 'javascript',
      level: 'error',
      environment: this.options.environment,
      tags: { app: this.options.app },
      transaction: path,
      exception: { values: [{ type, value }] },
      extra: { stack, ...(context ?? {}) },
    };
    const envelope = [
      JSON.stringify({ event_id: id, sent_at: new Date().toISOString(), dsn: this.target.dsn }),
      JSON.stringify({ type: 'event' }),
      JSON.stringify(event),
    ].join('\n');
    this.post(this.target.endpoint, envelope);
  }

  captureEvent(): void {
    // Product events are not sent to Sentry.
  }
}

/** Provider for `provideObservability(...)`; null when no DSN is configured. */
export function sentryTelemetrySink(options: SentrySinkOptions | null): Provider | undefined {
  if (!options?.dsn || !parseSentryDsn(options.dsn)) return undefined;
  return { provide: TELEMETRY_SINK, useValue: new SentryTelemetrySink(options) };
}
