import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { ASSURANCE_ENV, type AssuranceEnvironment } from '@assurance/auth';
import { IdeaDetailComponent } from './idea-detail.component';
import { IdeaNewComponent } from './idea-new.component';
import type { Idea, IdeaDetail } from './ideas-api';
import { IdeasBoardComponent } from './ideas-board.component';
import { SAFETY_CALLOUT } from './ideas-safety';

const testEnv: AssuranceEnvironment = {
  production: false,
  rootDomain: 'localhost',
  apiBaseUrl: 'http://api.test',
};
const API = 'http://api.test/api/suggestions';

function idea(over: Partial<Idea> = {}): Idea {
  return {
    id: 'i1',
    number: 4,
    title: 'Mirror at the dock 4 corner',
    body: 'Forklifts come round fast.',
    category: 'safety',
    categoryLabel: 'Safety at my site',
    location: 'Dock 4',
    status: 'new',
    statusLabel: 'New',
    author: { anonymous: true, name: 'Anonymous' },
    mine: false,
    voteCount: 3,
    commentCount: 0,
    voted: false,
    response: null,
    responseBy: null,
    respondedAt: null,
    hidden: false,
    hiddenReason: null,
    mergedInto: null,
    createdAt: '2026-12-16T02:00:00Z',
    lastActivityAt: '2026-12-16T02:00:00Z',
    hasUpdate: false,
    canEdit: false,
    ...over,
  };
}

describe('Ideas board pages', () => {
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: ASSURANCE_ENV, useValue: testEnv },
      ],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  async function settle(fixture: { detectChanges(): void; whenStable(): Promise<unknown> }) {
    await fixture.whenStable();
    fixture.detectChanges();
  }

  describe('IdeasBoardComponent', () => {
    async function open(list: Idea[]) {
      const fixture = TestBed.createComponent(IdeasBoardComponent);
      fixture.detectChanges();
      await Promise.resolve();
      // The board, then "My ideas" for the Update badge.
      const reqs = http.match((r) => r.url === API);
      expect(reqs).toHaveLength(2);
      reqs[0].flush({ suggestions: list });
      reqs[1].flush({ suggestions: [idea({ mine: true, hasUpdate: true })] });
      await settle(fixture);
      return fixture;
    }

    it('lists ideas sorted by votes with the anonymous name and the safety reminder', async () => {
      const fixture = await open([idea()]);
      const el: HTMLElement = fixture.nativeElement;
      expect(el.textContent).toContain('Mirror at the dock 4 corner');
      expect(el.textContent).toContain('Anonymous');
      expect(el.textContent).toContain('Tell your supervisor now');
      expect(el.querySelector('.ideas__badge')?.textContent?.trim()).toBe('1');
    });

    it('votes from the card without opening the idea', async () => {
      const fixture = await open([idea()]);
      (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>('.ivote')?.click();
      const req = http.expectOne(`${API}/i1/vote`);
      expect(req.request.body).toEqual({ vote: true });
      req.flush({ voted: true, voteCount: 4 });
      await settle(fixture);
      const btn = (fixture.nativeElement as HTMLElement).querySelector('.ivote');
      expect(btn?.getAttribute('aria-pressed')).toBe('true');
      expect(btn?.textContent).toContain('4');
    });

    it('does not offer a vote on a closed idea', async () => {
      const fixture = await open([idea({ status: 'done', statusLabel: 'Done' })]);
      const btn = (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>('.ivote');
      expect(btn?.disabled).toBe(true);
    });
  });

  describe('IdeaNewComponent', () => {
    it('shows the urgent-hazard callout only for safety ideas', async () => {
      const fixture = TestBed.createComponent(IdeaNewComponent);
      fixture.detectChanges();
      const el: HTMLElement = fixture.nativeElement;
      expect(el.querySelector('[data-testid="safety-callout"]')).toBeNull();
      el.querySelector<HTMLInputElement>('input[value="safety"]')?.click();
      fixture.detectChanges();
      const callout = el.querySelector('[data-testid="safety-callout"]');
      expect(callout?.textContent).toContain(SAFETY_CALLOUT.title);
      // The emergency line comes first (CSP review).
      expect(callout?.querySelector('li')?.textContent).toContain('call 911');
    });

    it('posts the idea and opens it', async () => {
      const fixture = TestBed.createComponent(IdeaNewComponent);
      const nav = jest.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
      const page = fixture.componentInstance as unknown as {
        title: string;
        body: string;
        anonymous: boolean;
        submit(): Promise<void>;
      };
      page.title = 'Mirror';
      page.body = 'Blind corner';
      page.anonymous = true;
      const done = page.submit();
      const req = http.expectOne(API);
      expect(req.request.body).toEqual({
        title: 'Mirror',
        body: 'Blind corner',
        category: 'workplace',
        location: '',
        anonymous: true,
      });
      req.flush(idea({ id: 'new1' }));
      await done;
      expect(nav).toHaveBeenCalledWith(['/ideas', 'new1']);
    });
  });

  describe('IdeaDetailComponent', () => {
    async function open(detail: IdeaDetail) {
      const fixture = TestBed.createComponent(IdeaDetailComponent);
      fixture.componentRef.setInput('id', 'i1');
      fixture.detectChanges();
      await Promise.resolve();
      http.expectOne(`${API}/i1`).flush(detail);
      await settle(fixture);
      return fixture;
    }

    it('shows the response and hides the admin panel from learners', async () => {
      const fixture = await open({
        suggestion: idea({
          status: 'planned',
          statusLabel: 'Planned',
          response: 'Ordering mirrors this week.',
          responseBy: 'Boss (your company)',
          respondedAt: '2026-12-16T03:00:00Z',
        }),
        comments: [],
        canModerate: false,
      });
      const el: HTMLElement = fixture.nativeElement;
      expect(el.textContent).toContain('Ordering mirrors this week.');
      expect(el.textContent).toContain('Your company plans to do it.');
      expect(el.querySelector('[data-testid="moderate-panel"]')).toBeNull();
    });

    it('lets an admin save status and response in one request', async () => {
      const fixture = await open({ suggestion: idea(), comments: [], canModerate: true });
      expect(
        (fixture.nativeElement as HTMLElement).querySelector('[data-testid="moderate-panel"]'),
      ).not.toBeNull();
      const page = fixture.componentInstance as unknown as {
        modStatus: string;
        modResponse: string;
        saveModeration(): Promise<void>;
      };
      page.modStatus = 'planned';
      page.modResponse = 'Next week.';
      const done = page.saveModeration();
      const req = http.expectOne(`${API}/i1/moderate`);
      expect(req.request.body).toEqual({ status: 'planned', response: 'Next week.' });
      req.flush(idea({ status: 'planned' }));
      await Promise.resolve();
      await Promise.resolve();
      http
        .expectOne(`${API}/i1`)
        .flush({ suggestion: idea({ status: 'planned' }), comments: [], canModerate: true });
      await done;
    });

    it('asks twice before withdrawing', async () => {
      const fixture = await open({
        suggestion: idea({ mine: true, canEdit: true }),
        comments: [],
        canModerate: false,
      });
      const nav = jest.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
      const page = fixture.componentInstance as unknown as { withdraw(): Promise<void> };
      await page.withdraw();
      http.expectNone(`${API}/i1`);
      const done = page.withdraw();
      http.expectOne((r) => r.method === 'DELETE' && r.url === `${API}/i1`).flush(null);
      await done;
      expect(nav).toHaveBeenCalledWith(['/ideas']);
    });
  });
});
