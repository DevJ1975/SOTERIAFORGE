import { SentryTelemetrySink, parseSentryDsn, sentryTelemetrySink } from './sentry-sink';

const DSN = 'https://abc123@o1.ingest.us.sentry.io/456';

describe('parseSentryDsn', () => {
  it('builds the envelope endpoint from the DSN', () => {
    expect(parseSentryDsn(DSN)?.endpoint).toBe(
      'https://o1.ingest.us.sentry.io/api/456/envelope/?sentry_version=7&sentry_key=abc123',
    );
  });

  it('rejects malformed or insecure DSNs', () => {
    expect(parseSentryDsn('')).toBeNull();
    expect(parseSentryDsn('http://abc@host/1')).toBeNull();
    expect(parseSentryDsn('https://host/1')).toBeNull();
    expect(parseSentryDsn('https://abc@host/not-a-number')).toBeNull();
  });
});

describe('SentryTelemetrySink', () => {
  function sink(maxEvents?: number) {
    const posts: { url: string; body: string }[] = [];
    const s = new SentryTelemetrySink(
      { dsn: DSN, environment: 'staging', app: 'learner', maxEvents },
      (url, body) => posts.push({ url, body }),
    );
    return { s, posts };
  }

  it('posts an envelope with the error, app tag and environment, and no user', () => {
    const { s, posts } = sink();
    s.captureError(new TypeError('boom'));
    expect(posts).toHaveLength(1);
    const [header, item, event] = posts[0].body.split('\n').map((l) => JSON.parse(l));
    expect(header.dsn).toBe(DSN);
    expect(item).toEqual({ type: 'event' });
    expect(event.exception.values[0]).toEqual({ type: 'TypeError', value: 'boom' });
    expect(event.tags).toEqual({ app: 'learner' });
    expect(event.environment).toBe('staging');
    expect(event.user).toBeUndefined();
  });

  it('drops repeats and stops at the per-page cap', () => {
    const { s, posts } = sink(2);
    s.captureError(new Error('same'));
    s.captureError(new Error('same'));
    s.captureError(new Error('two'));
    s.captureError(new Error('three'));
    expect(posts).toHaveLength(2);
  });

  it('ignores product events', () => {
    const { s, posts } = sink();
    s.captureEvent();
    expect(posts).toHaveLength(0);
  });
});

describe('sentryTelemetrySink', () => {
  it('is undefined without a usable DSN, so the console sink stays', () => {
    expect(sentryTelemetrySink(null)).toBeUndefined();
    expect(sentryTelemetrySink({ dsn: '', app: 'x' })).toBeUndefined();
    expect(sentryTelemetrySink({ dsn: DSN, app: 'x' })).toBeDefined();
  });
});
