import { TestBed } from '@angular/core/testing';
import type { Deck } from '@assurance/lms-core';
import { SlideDeckPlayerComponent, transitionClass } from './slide-deck-player.component';

const deck: Deck = {
  format: 1,
  slides: [
    { id: 's1', title: 'Lock it out', blocks: [{ type: 'text', id: 't1', text: 'Step one' }] },
    { id: 's2', title: 'Hidden', blocks: [], hidden: true },
    {
      id: 's3',
      title: 'Tag it out',
      blocks: [{ type: 'callout', id: 'c1', tone: 'hazard', text: 'Stored energy' }],
      transition: 'fade',
      background: { kind: 'color', color: '#0B3D5C' },
    },
  ],
};

describe('SlideDeckPlayerComponent', () => {
  function render() {
    const fixture = TestBed.createComponent(SlideDeckPlayerComponent);
    fixture.componentRef.setInput('deck', deck);
    fixture.detectChanges();
    return fixture;
  }

  it('skips hidden slides and moves with Next and Back', () => {
    const fixture = render();
    const el: HTMLElement = fixture.nativeElement;
    expect(el.textContent).toContain('Slide 1 of 2');
    expect(el.textContent).toContain('Lock it out');
    fixture.componentInstance.go(1);
    fixture.detectChanges();
    expect(el.textContent).toContain('Slide 2 of 2');
    expect(el.textContent).toContain('Stored energy');
    expect(el.textContent).toContain('Finish');
    expect(el.querySelector('assurance-slide-view')?.className).toContain('deck__in--fade');
  });

  it('puts light text on a dark background colour', () => {
    const fixture = render();
    fixture.componentInstance.go(1);
    fixture.detectChanges();
    const slide = fixture.nativeElement.querySelector('.slide') as HTMLElement;
    expect(slide.style.color).toBe('rgb(255, 255, 255)');
  });

  it('names a transition class per direction', () => {
    expect(transitionClass('slide', false)).toBe('deck__in--slide-back');
    expect(transitionClass(undefined, true)).toBe('');
  });

  it('preview: grades a question in the browser and holds Next until it is right', async () => {
    const fixture = TestBed.createComponent(SlideDeckPlayerComponent);
    fixture.componentRef.setInput('deck', {
      format: 1,
      slides: [
        {
          id: 's1',
          title: 'Check',
          blocks: [
            {
              type: 'question',
              id: 'q1',
              prompt: 'First step?',
              choices: [
                { id: 'a', text: 'Lock it out' },
                { id: 'b', text: 'Open it' },
              ],
              correct: ['a'],
              explain: 'Energy first.',
              xp: 10,
            },
          ],
        },
        { id: 's2', title: 'Next', blocks: [] },
      ],
    } satisfies Deck);
    fixture.detectChanges();
    const el: HTMLElement = fixture.nativeElement;
    const next = () =>
      Array.from(el.querySelectorAll('button')).find((b) =>
        b.textContent?.includes('Next'),
      ) as HTMLButtonElement;
    const answer = async (index: number) => {
      el.querySelectorAll('input')[index].dispatchEvent(new Event('change'));
      fixture.detectChanges();
      (
        Array.from(el.querySelectorAll('button')).find((b) =>
          b.textContent?.includes('Check my answer'),
        ) as HTMLButtonElement
      ).click();
      await fixture.whenStable();
      fixture.detectChanges();
    };
    expect(next().disabled).toBe(true);
    expect(el.textContent).toContain('Answer the question to carry on.');

    await answer(1);
    expect(el.textContent).toContain('Not quite');
    expect(next().disabled).toBe(true);

    await answer(0);
    expect(el.textContent).toContain('That’s it!');
    expect(el.textContent).toContain('Energy first.');
    expect(el.textContent).not.toContain('XP earned');
    expect(next().disabled).toBe(false);
  });
});
