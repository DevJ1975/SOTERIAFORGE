import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { SfSectionNavComponent, type SfSectionLink } from './sf-section-nav.component';

@Component({ standalone: true, template: '' })
class BlankComponent {}

const ITEMS: SfSectionLink[] = [
  { label: 'Home', link: '/', exact: true },
  { label: 'Members', link: '/members' },
  { label: 'Courses', link: '/courses' },
];

describe('SfSectionNavComponent', () => {
  async function setup() {
    TestBed.configureTestingModule({
      imports: [SfSectionNavComponent],
      providers: [
        provideRouter([
          { path: '', component: BlankComponent },
          { path: 'members', component: BlankComponent },
          { path: 'courses', component: BlankComponent },
        ]),
      ],
    });
    const fixture = TestBed.createComponent(SfSectionNavComponent);
    fixture.componentRef.setInput('items', ITEMS);
    fixture.componentRef.setInput('label', 'Admin sections');
    fixture.detectChanges();
    return fixture;
  }

  it('renders one link per section inside a named nav landmark', async () => {
    const fixture = await setup();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('nav')?.getAttribute('aria-label')).toBe('Admin sections');
    const links = Array.from(el.querySelectorAll('a'));
    expect(links.map((a) => a.textContent?.trim())).toEqual(['Home', 'Members', 'Courses']);
    expect(links.map((a) => a.getAttribute('href'))).toEqual(['/', '/members', '/courses']);
  });

  it('marks only the current section with aria-current', async () => {
    const fixture = await setup();
    await TestBed.inject(Router).navigateByUrl('/members');
    fixture.detectChanges();
    const current = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('[aria-current="page"]'),
    );
    expect(current.map((a) => a.textContent?.trim())).toEqual(['Members']);
  });
});
