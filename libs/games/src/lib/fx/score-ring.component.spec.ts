import { TestBed } from '@angular/core/testing';
import { SfxService } from '@assurance/sfx';
import { ScoreRingComponent } from './score-ring.component';

describe('ScoreRingComponent', () => {
  let play: jest.Mock;

  function render(score: number, passed: boolean) {
    play = jest.fn();
    // Reduced motion: the count jumps straight to the score, so the test needs no clock.
    window.matchMedia = jest.fn().mockReturnValue({ matches: true }) as never;
    TestBed.configureTestingModule({
      imports: [ScoreRingComponent],
      providers: [{ provide: SfxService, useValue: { play } }],
    });
    const fixture = TestBed.createComponent(ScoreRingComponent);
    fixture.componentRef.setInput('score', score);
    fixture.componentRef.setInput('passed', passed);
    fixture.detectChanges();
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  it('lands on a perfect score with the perfect sting', () => {
    const el = render(100, true);
    expect(el.textContent).toContain('100');
    expect(el.textContent).toContain('Perfect');
    expect(play.mock.calls.map(([id]) => id)).toContain('perfect');
  });

  it('a pass plays the pass jingle, a miss the gentle fail phrase', () => {
    expect(render(83, true).textContent).toContain('Passed');
    expect(play.mock.calls.map(([id]) => id)).toContain('pass');
    TestBed.resetTestingModule();
    expect(render(40, false).textContent).toContain('Keep going');
    expect(play.mock.calls.map(([id]) => id)).toContain('fail');
  });

  it('is hidden from screen readers (the host says the score in words)', () => {
    expect(render(50, false).querySelector('.ring')?.getAttribute('aria-hidden')).toBe('true');
  });
});
