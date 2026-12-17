import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { ASSURANCE_ENV, type AssuranceEnvironment } from '@assurance/auth';
import { collectReportContext, describeSpot, readReportAttributes } from './report-context';
import { ReportProblemComponent, ReportProblemService } from './report-problem.component';

const testEnv: AssuranceEnvironment = {
  production: false,
  rootDomain: 'localhost',
  apiBaseUrl: 'http://api.test',
};

/** A lesson page as the learner app marks it up, with a slide on screen. */
function markPage(): HTMLElement {
  const page = document.createElement('div');
  page.innerHTML = `
    <article data-report-ctx data-report-course-id="c1" data-report-lesson-id="l1"
             data-report-page-title="Pre-use inspection">
      <div data-report-ctx data-report-slide="7" data-report-slide-count="12"
           data-report-slide-id="s7" data-report-bogus="x"></div>
    </article>`;
  document.body.appendChild(page);
  return page;
}

describe('report context', () => {
  afterEach(() => (document.body.innerHTML = ''));

  it('reads data-report-* marks, numbers as numbers, unknown keys dropped', () => {
    markPage();
    expect(readReportAttributes(document)).toEqual({
      courseId: 'c1',
      lessonId: 'l1',
      pageTitle: 'Pre-use inspection',
      slide: 7,
      slideCount: 12,
      slideId: 's7',
    });
  });

  it('adds the path without its query, screen and language', () => {
    markPage();
    document.documentElement.lang = 'es';
    const win = {
      location: { pathname: '/courses/c1/lessons/l1' } as Location,
      innerWidth: 390,
      innerHeight: 844,
      navigator: { language: 'en-US', onLine: true } as Navigator,
    };
    const ctx = collectReportContext('learner', document, win);
    expect(ctx).toMatchObject({
      app: 'learner',
      path: '/courses/c1/lessons/l1',
      screen: '390x844',
      lang: 'es',
      online: true,
      slide: 7,
    });
    expect(describeSpot(ctx, true)).toBe('Pre-use inspection · diapositiva 7 de 12');
    expect(describeSpot(ctx, false)).toBe('Pre-use inspection · slide 7 of 12');
    document.documentElement.lang = '';
  });
});

describe('ReportProblemComponent', () => {
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [ReportProblemComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([]),
        { provide: ASSURANCE_ENV, useValue: testEnv },
      ],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
    document.body.innerHTML = '';
  });

  it('opens from the flag, needs a picture, then sends the reason with the spot', async () => {
    markPage();
    const fixture = TestBed.createComponent(ReportProblemComponent);
    fixture.detectChanges();
    const el: HTMLElement = fixture.nativeElement;
    (el.querySelector('.rp-flag') as HTMLButtonElement).click();
    fixture.detectChanges();
    // The open sheet is lifted to <body> (over the phone's bottom tabs).
    const doc = document;
    expect(doc.querySelector('[role="dialog"]')).not.toBeNull();
    expect(doc.querySelector('.rp-spot')?.textContent).toContain('slide 7 of 12');
    expect(doc.querySelectorAll('.rp-tile').length).toBe(6);

    // Send without a picture: asks for one, sends nothing.
    const send = () =>
      (
        Array.from(doc.querySelectorAll('.rp-actions button')).find((b) =>
          b.textContent?.includes('Send'),
        ) as HTMLButtonElement
      ).click();
    send();
    fixture.detectChanges();
    expect(doc.querySelector('[role="alert"]')?.textContent).toContain('Tap a picture');

    (doc.querySelectorAll('.rp-tile')[2] as HTMLButtonElement).click(); // video or sound
    fixture.detectChanges();
    send();
    const req = http.expectOne('http://api.test/api/support/problems');
    expect(req.request.body).toMatchObject({
      reason: 'media',
      note: '',
      blocking: false,
      context: { app: 'learner', lessonId: 'l1', slide: 7 },
    });
    req.flush({ number: '482917-000013' });
    await fixture.whenStable();
    fixture.detectChanges();
    expect(doc.querySelector('.rp-number')?.textContent).toBe('482917-000013');
  });

  it('opens when a page asks (the link under a lesson)', () => {
    const fixture = TestBed.createComponent(ReportProblemComponent);
    fixture.detectChanges();
    TestBed.inject(ReportProblemService).open();
    fixture.detectChanges();
    expect(document.querySelector('[role="dialog"]')).not.toBeNull();
  });

  it('speaks Spanish when the page is in Spanish', () => {
    document.documentElement.lang = 'es-MX';
    const fixture = TestBed.createComponent(ReportProblemComponent);
    fixture.detectChanges();
    (fixture.nativeElement.querySelector('.rp-flag') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(document.querySelector('#rp-title')?.textContent).toContain('Reportar un problema');
    document.documentElement.lang = '';
  });
});
