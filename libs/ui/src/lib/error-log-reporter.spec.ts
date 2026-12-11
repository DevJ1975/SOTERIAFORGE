import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Injector } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { ForgeErrorLogReporter } from './error-log-reporter';

describe('ForgeErrorLogReporter', () => {
  let http: HttpTestingController;
  let reporter: ForgeErrorLogReporter;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
    reporter = new ForgeErrorLogReporter(TestBed.inject(Injector), 'learner', 'https://api.x/', 2);
  });

  afterEach(() => http.verify());

  it('posts the error with the app and page', () => {
    reporter.captureError(new TypeError('x is undefined'));
    const req = http.expectOne('https://api.x/api/errors/report');
    expect(req.request.body).toMatchObject({
      app: 'learner',
      errorType: 'TypeError',
      message: 'x is undefined',
    });
    req.flush(null, { status: 204, statusText: 'No Content' });
  });

  it('skips repeats, API failures, and stops after the limit', () => {
    reporter.captureError(new Error('a'));
    reporter.captureError(new Error('a'));
    reporter.captureError(new HttpErrorResponse({ status: 500 }));
    reporter.captureError(new Error('b'));
    reporter.captureError(new Error('c'));
    expect(http.match('https://api.x/api/errors/report')).toHaveLength(2);
  });

  it('does nothing without an API', () => {
    new ForgeErrorLogReporter(TestBed.inject(Injector), 'admin', '').captureError(new Error('a'));
    http.expectNone(() => true);
  });
});
