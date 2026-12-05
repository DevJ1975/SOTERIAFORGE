import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ASSURANCE_ENV, type AssuranceEnvironment } from '@assurance/auth';
import { MyTeamComponent } from './my-team.component';

const testEnv: AssuranceEnvironment = {
  production: false,
  rootDomain: 'localhost',
  apiBaseUrl: 'http://api.test',
};

describe('MyTeamComponent', () => {
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [MyTeamComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: ASSURANCE_ENV, useValue: testEnv },
      ],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it("lists the team's open training, ready to print", async () => {
    const fixture = TestBed.createComponent(MyTeamComponent);
    fixture.detectChanges();
    http.expectOne('http://api.test/api/workforce/my-team').flush({
      supervisorId: 's1',
      supervisorName: 'Pat',
      organization: 'Acme',
      generatedOn: '2026-12-05',
      members: [
        {
          memberId: 'm1',
          name: 'Sam',
          username: 'emp1001',
          positions: ['Forklift Operator'],
          items: [
            {
              courseTitle: 'Forklift safety',
              onboarding: false,
              state: 'overdue',
              availableOn: '2026-11-01',
              dueOn: '2026-12-01',
              expiresOn: null,
              progressPct: 20,
            },
          ],
        },
      ],
    });
    await fixture.whenStable();
    fixture.detectChanges();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain("Pat's team");
    expect(text).toContain('Sam');
    expect(text).toContain('Overdue');
    expect(text).toContain('Print list');
  });

  it('says so when nobody reports to you', async () => {
    const fixture = TestBed.createComponent(MyTeamComponent);
    fixture.detectChanges();
    http.expectOne('http://api.test/api/workforce/my-team').flush({
      supervisorId: 's1',
      supervisorName: 'Pat',
      organization: 'Acme',
      generatedOn: '2026-12-05',
      members: [],
    });
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Nobody reporting to you');
  });
});
