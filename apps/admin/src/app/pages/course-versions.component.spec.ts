import { TestBed } from '@angular/core/testing';
import { AuthoringApi } from '@assurance/lms-core';
import { CourseVersionsComponent } from './course-versions.component';

function versions(overrides: Record<string, unknown> = {}) {
  return {
    version: '2.0.0',
    changelog: [
      {
        version: '2.0.0',
        date: '2026-12-16',
        kind: 'major',
        changes: [{ section: 'Changed', items: ['New lockout steps.'] }],
      },
      {
        version: '1.0.0',
        date: '2026-12-01',
        kind: 'major',
        changes: [{ section: 'Added', items: ['First release.'] }],
      },
    ],
    completions: [
      { version: '1.0.0', learners: 2 },
      { version: '', learners: 1 },
    ],
    retrainingDue: [
      {
        enrollmentId: 'e1',
        memberId: 'm1',
        name: 'Ana Ruiz',
        completedAt: '2026-12-02T10:00:00Z',
        completedVersion: '1.0.0',
      },
      {
        enrollmentId: 'e2',
        memberId: 'm2',
        name: 'Ben Cole',
        completedAt: '2026-12-03T10:00:00Z',
        completedVersion: '1.0.0',
      },
    ],
    ...overrides,
  };
}

describe('CourseVersionsComponent', () => {
  const api = { versions: jest.fn(), retrain: jest.fn() };

  async function render() {
    const fixture = TestBed.createComponent(CourseVersionsComponent);
    fixture.componentRef.setInput('courseId', 'course-1');
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    return fixture;
  }

  beforeEach(async () => {
    jest.resetAllMocks();
    api.versions.mockResolvedValue(versions());
    await TestBed.configureTestingModule({
      imports: [CourseVersionsComponent],
      providers: [{ provide: AuthoringApi, useValue: api }],
    }).compileComponents();
  });

  it('stays hidden for a course with no version', async () => {
    api.versions.mockResolvedValue(versions({ version: '', changelog: [] }));
    const el: HTMLElement = (await render()).nativeElement;
    expect(el.querySelector('.cv')).toBeNull();
  });

  it('shows the changelog and finishes by version', async () => {
    const el: HTMLElement = (await render()).nativeElement;
    expect(el.textContent).toContain('New lockout steps.');
    const counts = el.querySelectorAll('.cv__counts li');
    expect(counts.length).toBe(2);
    expect(counts[0].textContent).toContain('1.0.0');
    expect(counts[0].textContent).toContain('2 learners');
    expect(counts[1].textContent).toContain('Before versions were recorded');
  });

  it('reopens only the picked learners by the due date', async () => {
    api.retrain.mockResolvedValue({ reopened: 1, skipped: 0 });
    const fixture = await render();
    const el: HTMLElement = fixture.nativeElement;
    const button = el.querySelector<HTMLButtonElement>('.cv__button')!;
    expect(button.disabled).toBe(true);

    const boxes = el.querySelectorAll<HTMLInputElement>('.cv__people input[type=checkbox]');
    boxes[0].click();
    fixture.detectChanges();
    expect(button.disabled).toBe(false);
    expect(button.textContent).toContain('Reopen for 1 learner');

    button.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(api.retrain).toHaveBeenCalledWith(
      'course-1',
      ['e1'],
      expect.stringMatching(/^\d{4}-\d{2}-\d{2}$/),
    );
    expect(api.versions).toHaveBeenCalledTimes(2);
    expect(el.querySelector('.cv__ok')?.textContent).toContain('Reopened for 1.');
  });

  it('select all picks everyone who is due', async () => {
    const fixture = await render();
    const el: HTMLElement = fixture.nativeElement;
    el.querySelector<HTMLInputElement>('.cv__row--all input')!.click();
    fixture.detectChanges();
    expect(el.querySelector('.cv__button')?.textContent).toContain('Reopen for 2 learners');
  });

  it('says nobody is due when the list is empty', async () => {
    api.versions.mockResolvedValue(versions({ retrainingDue: [] }));
    const el: HTMLElement = (await render()).nativeElement;
    expect(el.textContent).toContain('Nobody needs retraining for the current version.');
    expect(el.querySelector('.cv__button')).toBeNull();
  });
});
