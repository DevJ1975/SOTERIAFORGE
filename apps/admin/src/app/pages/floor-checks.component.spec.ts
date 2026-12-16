import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { FloorCheckApi, type FloorCheckRow } from '@assurance/lms-core';
import { FloorChecksComponent } from './floor-checks.component';

const row = (over: Partial<FloorCheckRow> = {}): FloorCheckRow => ({
  lessonId: 'l1',
  lessonTitle: 'Supervisor floor check',
  courseId: 'c1',
  courseTitle: 'HazCom',
  memberId: 'm1',
  memberName: 'Dee Learner',
  checklist: [
    { title: 'Finds the SDS', body: '' },
    { title: 'Walks to the eyewash', body: '' },
  ],
  signoff: null,
  ...over,
});

describe('FloorChecksComponent', () => {
  function setup(rows: FloorCheckRow[] = [row()]) {
    const api = {
      list: jest.fn().mockResolvedValue(rows),
      signOff: jest.fn().mockResolvedValue({ signoff: {}, progressPct: 100, completed: true }),
    };
    TestBed.configureTestingModule({
      imports: [FloorChecksComponent],
      providers: [provideRouter([]), { provide: FloorCheckApi, useValue: api }],
    });
    const fixture = TestBed.createComponent(FloorChecksComponent);
    fixture.detectChanges();
    return { fixture, api, el: fixture.nativeElement as HTMLElement };
  }

  async function settle(fixture: ReturnType<typeof setup>['fixture']) {
    await fixture.whenStable();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  }

  it('lists learners waiting for their floor check', async () => {
    const { fixture, api, el } = setup();
    await settle(fixture);
    expect(api.list).toHaveBeenCalledWith('pending');
    expect(el.textContent).toContain('Dee Learner');
    expect(el.textContent).toContain('Start check');
  });

  it('signs off only once every item is ticked', async () => {
    const { fixture, api, el } = setup();
    await settle(fixture);
    (el.querySelector('.fc__row button') as HTMLButtonElement).click();
    await settle(fixture);
    const submit = () => el.querySelector('button[type=submit]') as HTMLButtonElement;
    expect(submit().disabled).toBe(true);

    const boxes = el.querySelectorAll<HTMLInputElement>('input[type=checkbox]');
    expect(boxes).toHaveLength(2);
    boxes[0].click();
    await settle(fixture);
    expect(submit().disabled).toBe(true);
    boxes[1].click();
    await settle(fixture);
    expect(submit().disabled).toBe(false);

    submit().click();
    await settle(fixture);
    expect(api.signOff).toHaveBeenCalledWith('l1', {
      memberId: 'm1',
      checks: [true, true],
      note: '',
    });
    expect(el.textContent).toContain("Signed off Dee Learner's floor check.");
  });
});
