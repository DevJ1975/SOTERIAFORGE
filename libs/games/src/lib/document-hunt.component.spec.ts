import { ComponentFixture, TestBed } from '@angular/core/testing';
import { SfxService } from '@assurance/sfx';
import { axe, toHaveNoViolations } from 'jest-axe';
import type { GameResult, ScenarioCardsConfig } from './card-game.model';
import { DocumentHuntComponent } from './document-hunt.component';

expect.extend(toHaveNoViolations);

const sections = [
  { id: 's4', number: 4, title: 'First-aid measures', lines: ['Eyes: rinse 15 minutes.'] },
  { id: 's6', number: 6, title: 'Accidental release measures', lines: ['Wear nitrile gloves.'] },
  { id: 's8', number: 8, title: 'Exposure controls/personal protection', lines: ['Goggles.'] },
];
const choices = (right: string) =>
  sections.map((s) => ({ id: s.id, text: `Section ${s.number}`, isCorrect: s.id === right }));

const config: ScenarioCardsConfig = {
  kind: 'scenario_cards',
  mode: 'document',
  title: 'SDS Explorer',
  document: { title: 'SAFETY DATA SHEET: Demo Degreaser', sections },
  scenarios: [
    { id: 'q1', prompt: 'Splash in the eye. Where is first aid?', choices: choices('s4') },
    { id: 'q2', prompt: 'A spill. What PPE for cleanup?', choices: choices('s6') },
  ],
};

describe('DocumentHuntComponent', () => {
  let fixture: ComponentFixture<DocumentHuntComponent>;
  let el: HTMLElement;
  let results: GameResult[];

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [DocumentHuntComponent],
      providers: [{ provide: SfxService, useValue: { preload: jest.fn(), play: jest.fn() } }],
    });
    fixture = TestBed.createComponent(DocumentHuntComponent);
    fixture.componentRef.setInput('config', config);
    results = [];
    fixture.componentInstance.completed.subscribe((r) => results.push(r));
    fixture.detectChanges();
    el = fixture.nativeElement;
  });

  afterEach(() => fixture.destroy());

  function tap(number: number): void {
    const found = Array.from(el.querySelectorAll<HTMLButtonElement>('.dh__sec-btn')).find((b) =>
      (b.textContent ?? '').includes(`Section ${number}`),
    );
    if (!found) throw new Error(`No section ${number}`);
    found.click();
    fixture.detectChanges();
  }

  function next(): void {
    (el.querySelector('.dh__action') as HTMLButtonElement).click();
    fixture.detectChanges();
  }

  it('renders the whole document with no accessibility violations', async () => {
    expect(el.querySelectorAll('.dh__sec')).toHaveLength(3);
    expect(await axe(el)).toHaveNoViolations();
  });

  it('a wrong tap hints, the first tap is the graded answer', () => {
    tap(8);
    expect(el.querySelector('.dh__action')).toBeNull();
    expect(el.querySelector('.dh__hint')?.textContent).toContain('Not section 8');
    tap(4);
    next();
    tap(6);
    next();
    expect(results).toHaveLength(1);
    expect(results[0]).toMatchObject({
      kind: 'scenario_cards',
      totalItems: 2,
      correctCount: 1,
      score: 50,
      responses: { choices: { q1: 's8', q2: 's6' } },
    });
  });
});
