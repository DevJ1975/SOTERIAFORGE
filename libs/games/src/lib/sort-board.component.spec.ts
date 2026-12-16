import { ComponentFixture, TestBed } from '@angular/core/testing';
import { SfxService } from '@assurance/sfx';
import { axe, toHaveNoViolations } from 'jest-axe';
import type { GameResult, SortBucketsConfig } from './card-game.model';
import { SortBoardComponent } from './sort-board.component';

expect.extend(toHaveNoViolations);

const config: SortBucketsConfig = {
  kind: 'sort_buckets',
  title: 'Name the parts',
  cards: [
    { id: 'forks', label: 'Forks' },
    { id: 'guard', label: 'Overhead guard' },
  ],
  buckets: [
    { id: 'lift', label: 'Lifts the load', correctCardIds: ['forks'] },
    { id: 'protect', label: 'Protects you', correctCardIds: ['guard'] },
  ],
};

/** jsdom has no DataTransfer; this carries the dragged card id the same way. */
function dragEvent(type: string, data: Record<string, string>): Event {
  const event = new Event(type, { bubbles: true, cancelable: true });
  Object.defineProperty(event, 'dataTransfer', {
    value: {
      effectAllowed: '',
      setData: (k: string, v: string) => (data[k] = v),
      getData: (k: string) => data[k] ?? '',
    },
  });
  return event;
}

describe('SortBoardComponent', () => {
  let fixture: ComponentFixture<SortBoardComponent>;
  let el: HTMLElement;
  let results: GameResult[];

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [SortBoardComponent],
      providers: [
        {
          provide: SfxService,
          useValue: { preload: jest.fn(), play: jest.fn(), playStreak: jest.fn(), panFor: () => 0 },
        },
      ],
    });
    fixture = TestBed.createComponent(SortBoardComponent);
    fixture.componentRef.setInput('config', config);
    results = [];
    fixture.componentInstance.completed.subscribe((r) => results.push(r));
    fixture.detectChanges();
    el = fixture.nativeElement;
  });

  function card(label: string): HTMLButtonElement {
    const found = Array.from(el.querySelectorAll<HTMLButtonElement>('.sb__card')).find((b) =>
      (b.textContent ?? '').includes(label),
    );
    if (!found) throw new Error(`No card "${label}"`);
    return found;
  }

  function bucket(index: number): HTMLElement {
    return el.querySelectorAll<HTMLElement>('.sb__bucket')[index];
  }

  function dragTo(label: string, target: HTMLElement) {
    const data: Record<string, string> = {};
    card(label).dispatchEvent(dragEvent('dragstart', data));
    target.dispatchEvent(dragEvent('dragover', data));
    target.dispatchEvent(dragEvent('drop', data));
    fixture.detectChanges();
  }

  function selectInto(label: string, index: number) {
    card(label).click();
    fixture.detectChanges();
    bucket(index).querySelector<HTMLButtonElement>('.sb__zone-btn')?.click();
    fixture.detectChanges();
  }

  it('starts with every card in the tray and nothing to check', () => {
    expect(el.querySelectorAll('.sb__tray .sb__card')).toHaveLength(2);
    const check = el.querySelector<HTMLButtonElement>('.sb__action');
    expect(check?.disabled).toBe(true);
  });

  it('moves a card when it is dragged into a bucket', () => {
    dragTo('Forks', bucket(0));
    expect(bucket(0).textContent).toContain('Forks');
    expect(el.querySelectorAll('.sb__tray .sb__card')).toHaveLength(1);
    expect(el.querySelector('.sb__status')?.textContent).toContain(
      'Forks placed in Lifts the load. 1 left.',
    );
  });

  it('moves a card without dragging: select it, then select the bucket', () => {
    card('Overhead guard').click();
    fixture.detectChanges();
    const target = bucket(1).querySelector<HTMLButtonElement>('.sb__zone-btn');
    expect(target?.getAttribute('aria-label')).toBe('Put Overhead guard in Protects you');
    target?.click();
    fixture.detectChanges();
    expect(bucket(1).textContent).toContain('Overhead guard');
  });

  it('lets a placed card be moved again or returned to the tray', () => {
    dragTo('Forks', bucket(1));
    dragTo('Forks', bucket(0));
    expect(bucket(0).textContent).toContain('Forks');
    dragTo('Forks', el.querySelector<HTMLElement>('.sb__tray') as HTMLElement);
    expect(el.querySelectorAll('.sb__tray .sb__card')).toHaveLength(2);
  });

  it('scores the board and marks each card right or wrong', async () => {
    dragTo('Forks', bucket(0));
    selectInto('Overhead guard', 0);
    el.querySelector<HTMLButtonElement>('.sb__action')?.click();
    await new Promise((r) => setTimeout(r));
    fixture.detectChanges();
    expect(results).toHaveLength(1);
    expect(results[0]).toMatchObject({
      kind: 'sort_buckets',
      totalItems: 2,
      correctCount: 1,
      score: 50,
      responses: { placements: { forks: expect.any(String), guard: expect.any(String) } },
    });
    expect(card('Forks').className).toContain('sb__card--right');
    expect(card('Overhead guard').className).toContain('sb__card--wrong');
    expect(el.querySelector('.sb__done')?.textContent).toContain('1 of 2');
  });

  it('shows a picture on a picture card, keeping the label as its name', () => {
    fixture.componentRef.setInput('config', {
      ...config,
      cards: [
        { id: 'forks', label: 'Forks', imageUrl: 'asset:7d1b8a52-55a5-4a8e-9a37-0d7a3f9e2b11' },
        { id: 'guard', label: 'Overhead guard', imageUrl: 'https://files.example/guard.jpg' },
      ],
    });
    fixture.componentRef.setInput('cardImages', { forks: 'https://files.example/forks.jpg?sig=1' });
    fixture.detectChanges();
    const imgs = Array.from(el.querySelectorAll<HTMLImageElement>('.sb__card img'));
    expect(imgs.map((i) => i.getAttribute('src'))).toEqual([
      'https://files.example/forks.jpg?sig=1',
      'https://files.example/guard.jpg',
    ]);
    expect(imgs.every((i) => i.getAttribute('alt') === '')).toBe(true);
    expect(el.querySelector('.sb__card')?.textContent).toContain('Forks');
  });

  it('has no accessibility violations', async () => {
    dragTo('Forks', bucket(0));
    expect(await axe(el)).toHaveNoViolations();
  });
});

describe('SortBoardComponent — label layout (Label Bench)', () => {
  it('draws the label parts in label order and puts the "off" tray outside the label', () => {
    TestBed.configureTestingModule({
      imports: [SortBoardComponent],
      providers: [
        {
          provide: SfxService,
          useValue: { preload: jest.fn(), play: jest.fn(), playStreak: jest.fn(), panFor: () => 0 },
        },
      ],
    });
    const fixture = TestBed.createComponent(SortBoardComponent);
    fixture.componentRef.setInput('config', {
      kind: 'sort_buckets',
      layout: 'label',
      title: 'Label Bench',
      cards: [
        { id: 'n', label: 'DG-40' },
        { id: 'd', label: 'DANGER' },
        { id: 'p', label: 'Price' },
      ],
      buckets: [
        { id: 'off', zone: 'off', label: 'Not on the label', correctCardIds: ['p'] },
        { id: 'sig', zone: 'signal', label: 'Signal word', correctCardIds: ['d'] },
        { id: 'prod', zone: 'product', label: 'Product identifier', correctCardIds: ['n'] },
      ],
    } as SortBucketsConfig);
    fixture.detectChanges();
    const el: HTMLElement = fixture.nativeElement;
    const zones = Array.from(el.querySelectorAll('.sb__buckets--label .sb__bucket')).map((b) =>
      b.getAttribute('data-zone'),
    );
    expect(zones).toEqual(['product', 'signal']);
    expect(el.querySelector('.sb__leftovers .sb__bucket')?.getAttribute('data-zone')).toBe('off');
  });
});
