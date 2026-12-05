import {
  addBlock,
  addSlide,
  duplicateSlide,
  emptyDeck,
  isVimeoUrl,
  moveSlide,
  newBlock,
  newSlide,
  removeSlide,
  setTransition,
  textColorOn,
} from './deck-edit';
import { fitWidth } from './shrink-image';

describe('deck edits', () => {
  it('adds, duplicates with fresh ids, moves and removes slides', () => {
    const a = newSlide('A');
    const b = newSlide('B');
    let deck = addSlide(addSlide(emptyDeck(), undefined, a), undefined, b);
    deck = addBlock(deck, a.id, newBlock('text'));
    const dup = duplicateSlide(deck, a.id)!;
    expect(dup.deck.slides.map((s) => s.title)).toEqual(['A', 'A', 'B']);
    expect(dup.copy.id).not.toBe(a.id);
    expect(dup.copy.blocks[0].id).not.toBe(dup.deck.slides[0].blocks[0].id);
    deck = moveSlide(dup.deck, b.id, -1);
    expect(deck.slides.map((s) => s.title)).toEqual(['A', 'B', 'A']);
    expect(moveSlide(deck, a.id, -1)).toBe(deck);
    expect(removeSlide(deck, b.id).slides).toHaveLength(2);
  });

  it('ids follow the deck rules', () => {
    expect(newSlide().id).toMatch(/^s-[a-z0-9]+$/);
    expect(newBlock('picture').id).toMatch(/^pic-[a-z0-9]+$/);
  });

  it('applies a transition to one slide or all, and none clears it', () => {
    let deck = addSlide(addSlide(emptyDeck()), undefined);
    deck = setTransition(deck, 'all', 'fade');
    expect(deck.slides.every((s) => s.transition === 'fade')).toBe(true);
    deck = setTransition(deck, deck.slides[0].id, 'none');
    expect(deck.slides[0].transition).toBeUndefined();
  });

  it('accepts Vimeo links only', () => {
    expect(isVimeoUrl('https://vimeo.com/76979871')).toBe(true);
    expect(isVimeoUrl('https://player.vimeo.com/video/1')).toBe(true);
    expect(isVimeoUrl('http://vimeo.com/1')).toBe(false);
    expect(isVimeoUrl('https://vimeo.com.evil.example/1')).toBe(false);
    expect(isVimeoUrl('not a url')).toBe(false);
  });

  it('picks readable text for a background colour', () => {
    expect(textColorOn('#0B3D5C')).toBe('#ffffff');
    expect(textColorOn('#FFF3B0')).toBe('#111827');
  });

  it('shrinks wide pictures to 1920 px and keeps the shape', () => {
    expect(fitWidth(4000, 3000)).toEqual({ width: 1920, height: 1440 });
    expect(fitWidth(800, 600)).toEqual({ width: 800, height: 600 });
  });
});
