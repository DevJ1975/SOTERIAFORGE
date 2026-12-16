import { Component, viewChild } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import {
  SF_TOUR_LANG_KEY,
  SfFirstRunTourComponent,
  type SfTourStep,
  initialTourLang,
  sfHelpCenterUrl,
  sfTourSeenKey,
  shouldStartTour,
} from './sf-first-run-tour.component';

const store = (value: string | null) => ({ getItem: () => value });
const base = {
  seenKey: 'forge.tour.learner.m1',
  search: '',
  userAgent: 'Mozilla/5.0 (iPhone) Safari',
  webdriver: false,
  local: store(null),
};

describe('shouldStartTour', () => {
  it('starts for someone who has not seen it', () => {
    expect(shouldStartTour(base)).toBe(true);
  });

  it('does not start twice for the same person', () => {
    expect(shouldStartTour({ ...base, local: store('2026-12-10') })).toBe(false);
  });

  it('skips automated browsers and crawlers', () => {
    expect(shouldStartTour({ ...base, webdriver: true })).toBe(false);
    expect(shouldStartTour({ ...base, userAgent: 'HeadlessChrome/140' })).toBe(false);
  });

  it('?tour=1 forces it and ?tour=0 turns it off', () => {
    expect(
      shouldStartTour({ ...base, webdriver: true, local: store('x'), search: '?tour=1' }),
    ).toBe(true);
    expect(shouldStartTour({ ...base, search: '?a=b&tour=0' })).toBe(false);
  });

  it('stays quiet when storage is blocked', () => {
    const broken = {
      getItem: () => {
        throw new Error('blocked');
      },
    };
    expect(shouldStartTour({ ...base, local: broken })).toBe(false);
  });
});

describe('initialTourLang and helpers', () => {
  it('uses the saved pick, then the device language', () => {
    expect(initialTourLang(store('es'), ['en-US'])).toBe('es');
    expect(initialTourLang(store(null), ['es-MX', 'en'])).toBe('es');
    expect(initialTourLang(store(null), ['en-US'])).toBe('en');
    expect(initialTourLang(null, [])).toBe('en');
  });

  it('keys "seen" per tour and per person', () => {
    expect(sfTourSeenKey('admin', 'u1')).toBe('forge.tour.admin.u1');
  });

  it('points at the public help center', () => {
    expect(sfHelpCenterUrl('soteriaforge.online')).toBe(
      'https://www.soteriaforge.online/support/help',
    );
    expect(sfHelpCenterUrl('www.example.com')).toBe('https://www.example.com/support/help');
    expect(sfHelpCenterUrl('localhost')).toBe('https://www.soteriaforge.online/support/help');
  });
});

const STEPS: readonly SfTourStep[] = [
  { en: { title: 'Hello', body: 'First' }, es: { title: 'Hola', body: 'Primero' } },
  {
    target: '#target',
    en: { title: 'Nav', body: 'Second' },
    es: { title: 'Navegación', body: 'Segundo' },
  },
];

@Component({
  standalone: true,
  imports: [SfFirstRunTourComponent],
  template: `<button id="target">x</button>
    <sf-first-run-tour tourId="learner" [steps]="steps" userKey="m1" [enabled]="false" />`,
})
class HostComponent {
  steps = STEPS;
  tour = viewChild.required(SfFirstRunTourComponent);
}

describe('SfFirstRunTourComponent', () => {
  afterEach(() => localStorage.clear());

  function setup() {
    TestBed.configureTestingModule({ imports: [HostComponent] });
    const fixture = TestBed.createComponent(HostComponent);
    fixture.detectChanges();
    return fixture;
  }

  it('walks the steps, switches language, and remembers when done', () => {
    const fixture = setup();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('.sf-tour')).toBeNull();

    fixture.componentInstance.tour().start();
    fixture.detectChanges();
    expect(el.querySelector('[role="dialog"]')).not.toBeNull();
    expect(el.querySelector('.sf-tour__title')?.textContent).toContain('Hello');
    expect(el.querySelector('.sf-tour__count')?.textContent).toContain('1 of 2');

    const es = Array.from(el.querySelectorAll<HTMLButtonElement>('.sf-tour__lang button')).find(
      (b) => b.textContent?.trim() === 'ES',
    )!;
    es.click();
    fixture.detectChanges();
    expect(el.querySelector('.sf-tour__title')?.textContent).toContain('Hola');
    expect(localStorage.getItem(SF_TOUR_LANG_KEY)).toBe('es');

    (el.querySelector('.sf-tour__btn') as HTMLButtonElement).click(); // Siguiente
    fixture.detectChanges();
    expect(el.querySelector('.sf-tour__title')?.textContent).toContain('Navegación');

    const buttons = Array.from(el.querySelectorAll<HTMLButtonElement>('.sf-tour__btn'));
    buttons[buttons.length - 1].click(); // Entendido
    fixture.detectChanges();
    expect(el.querySelector('.sf-tour')).toBeNull();
    expect(localStorage.getItem(sfTourSeenKey('learner', 'm1'))).not.toBeNull();
  });

  it('Escape skips the tour and marks it seen', () => {
    const fixture = setup();
    fixture.componentInstance.tour().start();
    fixture.detectChanges();
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('.sf-tour')).toBeNull();
    expect(localStorage.getItem(sfTourSeenKey('learner', 'm1'))).not.toBeNull();
  });
});
