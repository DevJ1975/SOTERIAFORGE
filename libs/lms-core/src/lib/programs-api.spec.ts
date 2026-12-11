import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ASSURANCE_ENV } from '@assurance/auth';
import { ProgramsApi } from './programs-api';

const base = 'https://api.example.com';

describe('ProgramsApi', () => {
  let api: ProgramsApi;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: ASSURANCE_ENV, useValue: { apiBaseUrl: base } },
      ],
    });
    api = TestBed.inject(ProgramsApi);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
    TestBed.resetTestingModule();
  });

  it('loads my classes and invites', async () => {
    const pending = api.mine();
    http
      .expectOne(`${base}/api/programs/mine`)
      .flush({ classes: [], coordinating: [], invites: [] });
    expect((await pending).invites).toEqual([]);
  });

  it('answers an invite', async () => {
    const pending = api.answerInvite('inv-1', true);
    const req = http.expectOne(`${base}/api/programs/invites/inv-1`);
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({ accept: true });
    req.flush(null, { status: 204, statusText: 'No Content' });
    await pending;
  });
});
