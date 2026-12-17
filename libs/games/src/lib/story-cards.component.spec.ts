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
      practice: 'Eyewash Drill (3D), in Lesson 7.',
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

  let played: string[];

  beforeEach(() => {
    played = [];
    // jsdom has no media playback: record what Ray would say.
    (globalThis as { Audio?: unknown }).Audio = class {
      constructor(readonly src: string) {}
      play(): Promise<void> {
        played.push(this.src);
        return Promise.resolve();
      }
      pause(): void {
        /* nothing playing in tests */
      }
    };
    TestBed.configureTestingModule({
      imports: [StoryCardsComponent],
      providers: [{ provide: SfxService, useValue: { preload: jest.fn(), play: jest.fn() } }],
    });
    fixture = TestBed.createComponent(StoryCardsComponent);
    fixture.componentRef.setInput('config', config);
    fixture.componentRef.setInput('images', {
      b1: 'https://files.example/b1.jpg',
      'audio:b1': 'https://files.example/b1-ray.mp3',
    });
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

  it('Ray reads a beat that has narration, and points to the hands-on drill after the right call', () => {
    expect(played).toEqual(['https://files.example/b1-ray.mp3']);
    click('.st__hear', 'Hear Coach Ray');
    expect(played.length).toBe(2);
    click('.st__choice', 'Set it aside');
    expect(el.textContent).not.toContain('Now do it yourself');
    click('.st__action', '');
    expect(el.querySelector('.st__hear')).toBeNull();
    click('.st__choice', 'Eyewash now');
    expect(el.textContent).toContain('Now do it yourself: Eyewash Drill (3D), in Lesson 7.');
  });

  it("Ray reads a choice's outcome and coaching when it has a clip", () => {
    fixture.componentRef.setInput('images', {
      'audio:b1': 'https://files.example/b1-ray.mp3',
      'audio:b1:use': 'https://files.example/b1-use-ray.mp3',
    });
    fixture.detectChanges();
    played.length = 0;
    click('.st__choice', 'Use it');
    expect(played).toEqual(['https://files.example/b1-use-ray.mp3']);
    // His button now replays the coaching, not the beat.
    click('.st__hear', 'Hear Coach Ray');
    expect(played).toEqual([
      'https://files.example/b1-use-ray.mp3',
      'https://files.example/b1-use-ray.mp3',
    ]);
    // A choice without a clip falls back to Listen (device voice).
    click('.st__action', '');
    click('.st__choice', 'Set it aside');
    expect(el.querySelector('.st__hear')).toBeNull();
    expect(el.querySelector('assurance-read-aloud')).not.toBeNull();
  });
});
