import { ComponentFixture, TestBed } from '@angular/core/testing';
import { SfxService } from '@assurance/sfx';
import { axe, toHaveNoViolations } from 'jest-axe';
import type { GameResult, ScenarioCardsConfig } from './card-game.model';
import { StoryCardsComponent } from './story-cards.component';

expect.extend(toHaveNoViolations);

const config: ScenarioCardsConfig = {
  kind: 'scenario_cards',
  mode: 'story',
  title: "Marco's shift",
  scenarios: [
    {
      id: 'b1',
      prompt: 'A jug has no label.',
      imageUrl: 'picture:story_b1',
      imageAlt: 'An unlabeled jug on a shelf',
      choices: [
        {
          id: 'use',
          text: 'Use it',
          isCorrect: false,
          outcome: 'It was not water.',
          feedback: 'Never guess.',
        },
        {
          id: 'tag',
          text: 'Set it aside and tell the lead',
          isCorrect: true,
          outcome: 'The lead labels it.',
        },
      ],
    },
    {
      id: 'b2',
      prompt: 'Splash in the eye.',
      choices: [
        { id: 'wash', text: 'Eyewash now', isCorrect: true },
        { id: 'sds', text: 'Read the SDS first', isCorrect: false },
      ],
    },
  ],
};

describe('StoryCardsComponent', () => {
  let fixture: ComponentFixture<StoryCardsComponent>;
  let el: HTMLElement;
  let results: GameResult[];

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [StoryCardsComponent],
      providers: [{ provide: SfxService, useValue: { preload: jest.fn(), play: jest.fn() } }],
    });
    fixture = TestBed.createComponent(StoryCardsComponent);
    fixture.componentRef.setInput('config', config);
    fixture.componentRef.setInput('images', { b1: 'https://files.example/b1.jpg' });
    results = [];
    fixture.componentInstance.completed.subscribe((r) => results.push(r));
    fixture.detectChanges();
    el = fixture.nativeElement;
  });

  function click(selector: string, text: string): void {
    const found = Array.from(el.querySelectorAll<HTMLButtonElement>(selector)).find((b) =>
      (b.textContent ?? '').includes(text),
    );
    if (!found) throw new Error(`No ${selector} "${text}"`);
    found.click();
    fixture.detectChanges();
  }

  it('has no accessibility violations and shows the beat picture', async () => {
    expect(el.querySelector('.st__img')?.getAttribute('src')).toBe('https://files.example/b1.jpg');
    expect(await axe(el)).toHaveNoViolations();
  });

  it('a wrong call shows the outcome and rewinds; only the first call is graded', () => {
    click('.st__choice', 'Use it');
    expect(el.textContent).toContain('It was not water.');
    expect(el.textContent).toContain('Never guess.');
    click('.st__action', '');
    click('.st__choice', 'Set it aside');
    click('.st__action', '');
    expect(el.textContent).toContain('Splash in the eye.');
    click('.st__choice', 'Eyewash now');
    click('.st__action', '');
    expect(results).toEqual([
      {
        kind: 'scenario_cards',
        totalItems: 2,
        correctCount: 1,
        score: 50,
        responses: { choices: { b1: 'use', b2: 'wash' } },
      },
    ]);
  });
});
