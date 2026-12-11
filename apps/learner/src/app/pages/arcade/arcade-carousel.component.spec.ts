import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import type { ApiArcadeGame } from '@assurance/lms-core';
import {
  ArcadeCarouselComponent,
  MAX_SLIDES,
  SLIDE_MS,
  artFor,
  attractOrder,
} from './arcade-carousel.component';

const game = (over: Partial<ApiArcadeGame>): ApiArcadeGame => ({
  key: 'forklift/m01',
  title: 'Shift 1',
  category: 'equipment',
  kind: 'procedure',
  ranked: true,
  daily: false,
  lessonId: 'l1',
  courseId: 'c1',
  enrolled: true,
  best: null,
  ...over,
});

describe('attractOrder', () => {
  it('puts the daily first, then unplayed ranked, played ranked, then practice', () => {
    const best = { score: 90, clean: true, passed: true, rankedAttempts: 1 };
    const order = attractOrder([
      game({ key: 'p/quiz', title: 'A quiz', ranked: false }),
      game({ key: 'p/played', title: 'B played', best }),
      game({ key: 'p/new', title: 'C new' }),
      game({ key: 'fire/pass-check', title: 'D daily', daily: true }),
    ]).map((g) => g.key);
    expect(order).toEqual(['fire/pass-check', 'p/new', 'p/played', 'p/quiz']);
  });

  it(`shows at most ${MAX_SLIDES} cabinets`, () => {
    const many = Array.from({ length: 17 }, (_, i) => game({ key: `forklift/m${i}` }));
    expect(attractOrder(many)).toHaveLength(MAX_SLIDES);
  });
});

describe('artFor', () => {
  it('uses the pack art, then the category art', () => {
    expect(artFor({ key: 'fire/pass-check', category: 'general-industry' })).toBe(
      'assets/arcade/fire.jpg',
    );
    expect(artFor({ key: 'forklift/skills', category: 'equipment' })).toBe(
      'assets/arcade/forklift.jpg',
    );
    expect(artFor({ key: 'construction-core/pfas', category: 'construction' })).toBe(
      'assets/arcade/construction.jpg',
    );
  });
});

describe('ArcadeCarouselComponent', () => {
  let fixture: ComponentFixture<ArcadeCarouselComponent>;
  let el: HTMLElement;

  const current = (): string =>
    el.querySelector('.car__slide.is-on .car__title')?.textContent?.trim() ?? '';

  beforeEach(() => {
    jest.useFakeTimers();
    TestBed.configureTestingModule({
      imports: [ArcadeCarouselComponent],
      providers: [provideRouter([])],
    });
    fixture = TestBed.createComponent(ArcadeCarouselComponent);
    fixture.componentRef.setInput('games', [
      game({ key: 'a/1', title: 'Alpha' }),
      game({ key: 'b/2', title: 'Bravo' }),
      game({ key: 'c/3', title: 'Charlie' }),
    ]);
    fixture.detectChanges();
    el = fixture.nativeElement;
  });

  afterEach(() => jest.useRealTimers());

  it('advances on its own and wraps around', () => {
    expect(current()).toBe('Alpha');
    jest.advanceTimersByTime(SLIDE_MS);
    fixture.detectChanges();
    expect(current()).toBe('Bravo');
    jest.advanceTimersByTime(SLIDE_MS * 2);
    fixture.detectChanges();
    expect(current()).toBe('Alpha');
  });

  it('stops when paused and announces the slide', () => {
    (el.querySelector('[aria-label="Pause the carousel"]') as HTMLButtonElement).click();
    fixture.detectChanges();
    jest.advanceTimersByTime(SLIDE_MS * 3);
    fixture.detectChanges();
    expect(current()).toBe('Alpha');
    expect(el.querySelector('.car__viewport')?.getAttribute('aria-live')).toBe('polite');
  });

  it('stays still while hovered', () => {
    el.querySelector('.car')?.dispatchEvent(new Event('mouseenter'));
    jest.advanceTimersByTime(SLIDE_MS * 2);
    fixture.detectChanges();
    expect(current()).toBe('Alpha');
  });

  it('next, previous and the dots move it and stop the loop', () => {
    (el.querySelector('[aria-label="Next cabinet"]') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(current()).toBe('Bravo');
    (el.querySelector('[aria-label="Previous cabinet"]') as HTMLButtonElement).click();
    (el.querySelector('[aria-label="Previous cabinet"]') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(current()).toBe('Charlie');
    (el.querySelector('[aria-label="Show Bravo"]') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(current()).toBe('Bravo');
    jest.advanceTimersByTime(SLIDE_MS * 2);
    fixture.detectChanges();
    expect(current()).toBe('Bravo');
  });

  it('hides the slides that are not on show from assistive tech', () => {
    const hidden = el.querySelectorAll('.car__slide[aria-hidden="true"]');
    expect(hidden).toHaveLength(2);
  });

  it('emits the cabinet when High scores is pressed', () => {
    const seen: string[] = [];
    fixture.componentInstance.board.subscribe((g) => seen.push(g.key));
    (el.querySelector('.car__slide.is-on button.car__link') as HTMLButtonElement).click();
    expect(seen).toEqual(['a/1']);
  });
});
