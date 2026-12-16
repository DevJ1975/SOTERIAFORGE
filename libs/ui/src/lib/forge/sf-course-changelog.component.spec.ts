import { TestBed } from '@angular/core/testing';
import {
  SfCourseChangelogComponent,
  type SfCourseRelease,
  isOlder,
  releasesToShow,
} from './sf-course-changelog.component';

const CHANGELOG: SfCourseRelease[] = [
  {
    version: '1.1.0',
    date: '2026-12-15',
    kind: 'major',
    changes: [{ section: 'Changed', items: ['Lesson 6: go to the eyewash first.'] }],
  },
  {
    version: '0.4.0',
    date: '2026-12-11',
    kind: 'minor',
    changes: [{ section: 'Fixed', items: ['Scan the chemical area: new spot.'] }],
  },
];

function render(inputs: Record<string, unknown>): HTMLElement {
  const fixture = TestBed.createComponent(SfCourseChangelogComponent);
  for (const [key, value] of Object.entries(inputs)) fixture.componentRef.setInput(key, value);
  fixture.detectChanges();
  return fixture.nativeElement;
}

describe('SfCourseChangelogComponent', () => {
  it('compares versions number by number', () => {
    expect(isOlder('0.9.0', '0.10.0')).toBe(true);
    expect(isOlder('1.2.0', '1.2.0')).toBe(false);
    expect(isOlder('', '1.0.0')).toBe(false);
  });

  it('shows learners the newest notes, or everything since their version', () => {
    expect(releasesToShow(CHANGELOG).map((r) => r.version)).toEqual(['1.1.0']);
    expect(releasesToShow(CHANGELOG, '0.3.0').map((r) => r.version)).toEqual(['1.1.0', '0.4.0']);
    expect(releasesToShow([], '0.3.0')).toEqual([]);
  });

  it('renders nothing without a version', () => {
    expect(render({ version: '' }).textContent?.trim()).toBe('');
  });

  it('shows admins the whole history and flags a major change', () => {
    const text = render({ version: '1.1.0', changelog: CHANGELOG, mode: 'admin' }).textContent;
    expect(text).toContain("What's changed");
    expect(text).toContain('Version 1.1.0');
    expect(text).toContain('may need to retrain');
    expect(text).toContain('Scan the chemical area: new spot.');
    expect(text).toContain('First release');
  });

  it('marks a 0.x course as a draft waiting for sign-off', () => {
    const text = render({ version: '0.4.0', changelog: CHANGELOG.slice(1) }).textContent;
    expect(text).toContain('Draft: waiting for trainer sign-off');
  });
});
