import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ASSURANCE_ENV, type AssuranceEnvironment } from '@assurance/auth';
import { RoleBlueprintsComponent } from './role-blueprints.component';

const testEnv: AssuranceEnvironment = {
  production: false,
  rootDomain: 'localhost',
  apiBaseUrl: 'http://api.test',
};
const API = 'http://api.test/api/workforce';

const course = (key: string, extra: Record<string, unknown> = {}) => ({
  courseKey: key,
  title: key,
  courseId: null,
  courseStatus: null,
  availability: 'planned',
  cite: '29 CFR 1910',
  note: '',
  condition: '',
  defaultOn: true,
  onboarding: false,
  startOffsetDays: 0,
  dueWithinDays: 30,
  refresherMonths: null,
  inPosition: false,
  isNew: false,
  ...extra,
});

const track = {
  key: 'forge-manufacturing',
  version: '2026.12.1',
  title: 'Forge Manufacturing',
  industry: 'manufacturing',
  description: 'Plant safety',
  reviewStatus: 'draft',
  positions: [
    {
      key: 'forklift-operator',
      name: 'Forklift Operator',
      kind: 'position',
      titles: 'Forklift, reach truck',
      description: '',
      positionId: null,
      positionName: null,
      applied: false,
      outdated: false,
      requirements: [
        course('l01', { availability: 'ready', courseId: 'c1', courseStatus: 'published' }),
        course('yard', { condition: 'Only outdoors', defaultOn: false }),
      ],
    },
    {
      key: 'first-aid',
      name: 'First Aid Responder',
      kind: 'duty',
      titles: 'Responders',
      description: '',
      positionId: 'p9',
      positionName: 'First Aid Responder',
      applied: true,
      outdated: true,
      requirements: [
        course('bbp', { inPosition: true }),
        course('cpr', { isNew: true, availability: 'external' }),
      ],
    },
  ],
  gaps: [
    {
      courseKey: 'nfpa',
      title: 'NFPA 70E',
      tier: 1,
      cite: 'NFPA 70E',
      note: '',
      positions: ['Electrician'],
    },
  ],
};

interface Internals {
  togglePick(b: unknown): void;
  toggleCourse(b: unknown, c: unknown): void;
  apply(): Promise<void>;
  done(): string | null;
}

describe('RoleBlueprintsComponent', () => {
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [RoleBlueprintsComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: ASSURANCE_ENV, useValue: testEnv },
      ],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  async function load() {
    const fixture = TestBed.createComponent(RoleBlueprintsComponent);
    fixture.detectChanges();
    http.expectOne(`${API}/templates`).flush([{ key: 'forge-manufacturing', title: 'FM' }]);
    await Promise.resolve();
    await Promise.resolve();
    http.expectOne(`${API}/templates/forge-manufacturing`).flush(track);
    await fixture.whenStable();
    fixture.detectChanges();
    return { fixture, comp: fixture.componentInstance as unknown as Internals };
  }

  it('groups positions and duty add-ons and lists the coming-soon courses', async () => {
    const { fixture } = await load();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Forge Manufacturing track');
    expect(el.textContent).toContain('Duty add-ons');
    expect(el.textContent).toContain('Update: 1 new');
    expect(el.textContent).toContain('Citations under review');
    expect(el.querySelector('.rb__gaps')?.textContent).toContain('NFPA 70E');
  });

  it('sets up picked blueprints with default courses, conditional ones left out', async () => {
    const { comp } = await load();
    comp.togglePick(track.positions[0]);
    comp.togglePick(track.positions[1]);
    const applying = comp.apply();
    const post = http.expectOne(`${API}/templates/forge-manufacturing/apply`);
    expect(post.request.body).toEqual({
      positions: [
        { key: 'forklift-operator', courses: ['l01'] },
        // Already set up: only the course new to the blueprint.
        { key: 'first-aid', courses: ['cpr'] },
      ],
    });
    post.flush({
      result: {
        created: ['Forklift Operator'],
        linked: [],
        updated: ['First Aid Responder'],
        requirementsAdded: 1,
        pendingAdded: 2,
      },
      module: track,
    });
    await applying;
    expect(comp.done()).toContain('2 positions set up');
  });

  it('adds a conditional course when ticked', async () => {
    const { comp } = await load();
    const b = track.positions[0];
    comp.togglePick(b);
    comp.toggleCourse(b, b.requirements[1]);
    void comp.apply();
    const post = http.expectOne(`${API}/templates/forge-manufacturing/apply`);
    expect(post.request.body.positions[0].courses).toEqual(['l01', 'yard']);
    post.flush({
      result: { created: [], linked: [], updated: [], requirementsAdded: 0, pendingAdded: 0 },
      module: track,
    });
  });
});
