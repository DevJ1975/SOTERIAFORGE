import type { ProblemContext } from './support-api';

/*
 * What the Report a problem button knows about the spot, gathered from the page.
 *
 * Pages don't call the button; they mark themselves up instead. Any element can carry
 * `data-report-*` attributes, and the button reads every element marked
 * `data-report-ctx` when it opens:
 *
 *   <article data-report-ctx [attr.data-report-course-id]="courseId"
 *            [attr.data-report-lesson-id]="lessonId">        (lesson page)
 *     <div data-report-ctx [attr.data-report-slide]="index + 1"
 *          [attr.data-report-slide-count]="slides.length">   (slide player)
 *
 * Why attributes rather than a shared service: the slide player, quiz, games and sims
 * live in different libraries that shouldn't depend on the support library, and an
 * attribute can't go stale: when the slide component is gone, so is its slide number.
 * Elements are read in document order, so a deeper (more specific) one wins.
 */

const INT_KEYS = new Set(['slide', 'slideCount', 'question', 'questionCount']);
// Only these become context; the server drops anything else anyway.
const KEYS = new Set<string>([
  'courseId',
  'lessonId',
  'pageTitle',
  'slide',
  'slideCount',
  'slideId',
  'slideTitle',
  'question',
  'questionCount',
  'questionId',
  'questionText',
  'gameId',
  'gameTitle',
  'buildVersion',
]);

/** `data-report-slide-count` arrives as dataset key `reportSlideCount` -> `slideCount`. */
function keyOf(datasetKey: string): string | null {
  if (!datasetKey.startsWith('report') || datasetKey === 'reportCtx') return null;
  const rest = datasetKey.slice('report'.length);
  if (!rest) return null;
  const key = rest[0].toLowerCase() + rest.slice(1);
  return KEYS.has(key) ? key : null;
}

/** Everything the page has marked with `data-report-*` (deeper elements win). */
export function readReportAttributes(root: ParentNode): Partial<ProblemContext> {
  const out: Record<string, string | number> = {};
  for (const el of Array.from(root.querySelectorAll<HTMLElement>('[data-report-ctx]'))) {
    for (const [datasetKey, raw] of Object.entries(el.dataset)) {
      const key = keyOf(datasetKey);
      const value = (raw ?? '').trim();
      if (!key || !value) continue;
      if (INT_KEYS.has(key)) {
        const n = Number.parseInt(value, 10);
        if (Number.isFinite(n) && n > 0) out[key] = n;
      } else {
        out[key] = value.slice(0, 300);
      }
    }
  }
  return out as Partial<ProblemContext>;
}

/**
 * The full context for a report: the page's own marks plus what the browser can tell
 * (path without query, screen size, language, online). `win` and `doc` are passed in
 * so tests can use a fake page.
 */
export function collectReportContext(
  app: ProblemContext['app'],
  doc: Document,
  win: Pick<Window, 'location' | 'innerWidth' | 'innerHeight' | 'navigator'>,
  appVersion?: string,
): ProblemContext {
  const marks = readReportAttributes(doc);
  const context: ProblemContext = {
    app,
    // Path only: a query string can carry a sign-in token, and tickets are read by staff.
    path: win.location.pathname,
    pageTitle: marks.pageTitle || doc.title || undefined,
    screen: `${Math.round(win.innerWidth)}x${Math.round(win.innerHeight)}`,
    lang: doc.documentElement.lang || win.navigator.language || undefined,
    online: win.navigator.onLine,
    ...marks,
  };
  if (appVersion) context.appVersion = appVersion;
  return context;
}

/** "Forklift · Lesson 3 · slide 7" for the sheet, from what the page marked. */
export function describeSpot(context: ProblemContext, es: boolean): string {
  const bits: string[] = [];
  if (context.slide) {
    bits.push(
      `${es ? 'diapositiva' : 'slide'} ${context.slide}${context.slideCount ? (es ? ' de ' : ' of ') + context.slideCount : ''}`,
    );
  }
  if (context.question) {
    bits.push(
      `${es ? 'pregunta' : 'question'} ${context.question}${context.questionCount ? (es ? ' de ' : ' of ') + context.questionCount : ''}`,
    );
  }
  if (context.gameTitle) bits.push(context.gameTitle);
  const page = context.pageTitle ?? context.path ?? '';
  return [page, ...bits].filter(Boolean).join(' · ');
}
