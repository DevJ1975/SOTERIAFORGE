import { TestBed } from '@angular/core/testing';
import { SfxService } from '@assurance/sfx';
import { axe, toHaveNoViolations } from 'jest-axe';
import { type SortBucketsConfig, validateCardGameConfig } from './card-game.model';
import { gameSpeech } from './game-player.component';
import { SortBoardComponent } from './sort-board.component';

expect.extend(toHaveNoViolations);

/** A sort board for learners who don't read: picture cards, pictured bins. */
const bins: SortBucketsConfig = {
  kind: 'sort_buckets',
  title: 'Put each item in its bin',
  cards: [
    { id: 'rag', label: 'Oily rag', imageUrl: 'https://cdn/rag.jpg', pictureOnly: true },
    { id: 'can', label: 'Empty can', imageUrl: 'https://cdn/can.jpg' },
  ],
  buckets: [
    {
      id: 'red',
      label: 'Oily waste can',
      imageUrl: 'https://cdn/red-can.jpg',
      imageAlt: 'Red metal can with a lid',
      correctCardIds: ['rag'],
    },
    { id: 'blue', label: 'Recycling', correctCardIds: ['can'] },
  ],
};

describe('picture sort boards', () => {
  function render(config: SortBucketsConfig) {
    TestBed.configureTestingModule({
      imports: [SortBoardComponent],
      providers: [{ provide: SfxService, useValue: { preload: jest.fn(), play: jest.fn() } }],
    });
    const fixture = TestBed.createComponent(SortBoardComponent);
    fixture.componentRef.setInput('config', config);
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  it('a picture-only card hides its word but keeps it as the name', async () => {
    const el = render(bins);
    const rag = el.querySelectorAll<HTMLButtonElement>('.sb__card')[0];
    expect(rag.querySelector('img')?.getAttribute('src')).toBe('https://cdn/rag.jpg');
    expect(rag.querySelector('.sb__sr')?.textContent?.trim()).toBe('Oily rag');
    // The other card still shows its word.
    expect(el.querySelectorAll('.sb__card')[1].querySelector('.sb__sr')).toBeNull();
    expect(await axe(el)).toHaveNoViolations();
  });

  it('a box can show a picture of the real bin', () => {
    const el = render(bins);
    const imgs = el.querySelectorAll<HTMLImageElement>('.sb__bucket-img');
    expect(imgs).toHaveLength(1);
    expect(imgs[0].getAttribute('src')).toBe('https://cdn/red-can.jpg');
  });
});

describe('picture and read-aloud rules', () => {
  it('a picture-only card needs a picture, and a box picture needs alt text', () => {
    const bad: SortBucketsConfig = {
      ...bins,
      cards: [{ id: 'rag', label: 'Oily rag', pictureOnly: true }, bins.cards[1]],
      buckets: [{ ...bins.buckets[0], imageAlt: '' }, bins.buckets[1]],
    };
    expect(validateCardGameConfig(bad)).toEqual([
      'sort_buckets.buckets[0]: a bucket picture needs imageAlt',
      'sort_buckets.cards[0]: pictureOnly needs imageUrl',
    ]);
    expect(validateCardGameConfig(bins)).toEqual([]);
  });

  it('a read-aloud clip must be an uploaded file or https link', () => {
    expect(validateCardGameConfig({ ...bins, audioUrl: 'javascript:alert(1)' })).toEqual([
      'sort_buckets: audioUrl must be an uploaded file (asset:<id>) or an https link',
    ]);
    expect(
      validateCardGameConfig({ ...bins, audioUrl: 'asset:00000000-0000-4000-8000-000000000001' }),
    ).toEqual([]);
  });

  it('Listen reads the title, how to play, the boxes and the cards (never the answers)', () => {
    expect(gameSpeech(bins)).toBe(
      'Put each item in its bin. Drag each card into the box where it belongs. ' +
        'The boxes are: Oily waste can, Recycling. The cards are: Oily rag, Empty can.',
    );
  });
});
