import { TestBed } from '@angular/core/testing';
import type { Slide } from '@assurance/lms-core';
import { SlideViewComponent } from './slide-view.component';

/**
 * A slide with a question and an "I understand" box, as a learner sees it. Before the
 * 2026-12-16 fix, every click inside a learner's slide was cancelled (the block's click
 * binding evaluated to `false`, and Angular calls preventDefault() on that), so these
 * answers and the box never ticked. These tests click them the way a person does.
 */
const slide: Slide = {
  id: 's1',
  title: 'Check yourself',
  blocks: [
    {
      type: 'question',
      id: 'q1',
      prompt: 'Which one?',
      xp: 5,
      choices: [
        { id: 'a', text: 'A' },
        { id: 'b', text: 'B' },
      ],
    },
    {
      type: 'question',
      id: 'q2',
      prompt: 'Which ones?',
      xp: 5,
      multiple: true,
      choices: [
        { id: 'a', text: 'A' },
        { id: 'b', text: 'B' },
        { id: 'c', text: 'C' },
      ],
    },
    { type: 'acknowledge', id: 'ack', text: 'I understand' },
  ],
};

describe('SlideViewComponent', () => {
  function render(editable = false) {
    const fixture = TestBed.createComponent(SlideViewComponent);
    fixture.componentRef.setInput('slide', slide);
    fixture.componentRef.setInput('editable', editable);
    fixture.detectChanges();
    return fixture;
  }

  function inputs(el: HTMLElement, questionIndex: number): HTMLInputElement[] {
    const q = el.querySelectorAll('assurance-slide-question')[questionIndex];
    return Array.from(q.querySelectorAll('input'));
  }

  it('ticks a single-choice answer when the learner clicks its label', () => {
    const fixture = render();
    const el: HTMLElement = fixture.nativeElement;
    const labels = el
      .querySelectorAll<HTMLLabelElement>('assurance-slide-question')[0]
      .querySelectorAll<HTMLLabelElement>('.q__choice');
    labels[1].click();
    fixture.detectChanges();
    expect(inputs(el, 0).map((i) => i.checked)).toEqual([false, true]);
    labels[0].click();
    fixture.detectChanges();
    expect(inputs(el, 0).map((i) => i.checked)).toEqual([true, false]);
  });

  it('ticks and unticks "choose all that apply" boxes', () => {
    const fixture = render();
    const el: HTMLElement = fixture.nativeElement;
    const [a, , c] = inputs(el, 1);
    a.click();
    c.click();
    fixture.detectChanges();
    expect(inputs(el, 1).map((i) => i.checked)).toEqual([true, false, true]);
    c.click();
    fixture.detectChanges();
    expect(inputs(el, 1).map((i) => i.checked)).toEqual([true, false, false]);
    // The Check button wakes up once something is ticked.
    const check = el.querySelectorAll<HTMLButtonElement>('.q__check')[1];
    expect(check.disabled).toBe(false);
  });

  it('ticks the "I understand" box', () => {
    const fixture = render();
    const box = fixture.nativeElement.querySelector('.slide__ack input') as HTMLInputElement;
    box.click();
    expect(box.checked).toBe(true);
  });

  it('never cancels a learner click or Enter key inside a block', () => {
    const fixture = render();
    const block = fixture.nativeElement.querySelector('.slide__block') as HTMLElement;
    const click = new MouseEvent('click', { bubbles: true, cancelable: true });
    block.dispatchEvent(click);
    expect(click.defaultPrevented).toBe(false);
    const enter = new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true });
    block.dispatchEvent(enter);
    expect(enter.defaultPrevented).toBe(false);
  });

  it('still selects a block on click in the editor', () => {
    const fixture = render(true);
    const picked: string[] = [];
    fixture.componentInstance.blockSelected.subscribe((id) => picked.push(id));
    (fixture.nativeElement.querySelector('[data-block="ack"]') as HTMLElement).click();
    expect(picked).toEqual(['ack']);
  });
});
