import type { QuestionBlock } from './builder-api';
import {
  addBlock,
  addChoice,
  gradeLocally,
  removeChoice,
  setChoiceText,
  setMultiple,
  toggleCorrect,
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

  describe('questions', () => {
    const fresh = () => newBlock('question') as QuestionBlock;

    it('starts with two empty answers, none ticked, worth 10 XP', () => {
      const q = fresh();
      expect(q.choices.length).toBe(2);
      expect(q.correct).toEqual([]);
      expect(q.xp).toBe(10);
    });

    it('adds up to six answers and keeps at least two', () => {
      let q = fresh();
      for (let i = 0; i < 6; i++) q = addChoice(q);
      expect(q.choices.length).toBe(6);
      for (const c of [...q.choices]) q = removeChoice(q, c.id);
      expect(q.choices.length).toBe(2);
    });

    it('ticks one right answer, or several for choose-all-that-apply', () => {
      let q = addChoice(fresh());
      const [a, b, c] = q.choices.map((x) => x.id);
      q = toggleCorrect(toggleCorrect(q, a), b);
      expect(q.correct).toEqual([b]);
      q = setMultiple(q, true);
      q = toggleCorrect(toggleCorrect(q, c), a);
      expect(q.correct).toEqual([a, b, c]);
      q = setMultiple(q, false);
      expect(q.correct).toEqual([a]);
      expect(q.multiple).toBeUndefined();
    });

    it('removing an answer unticks it and text edits stay put', () => {
      let q = addChoice(fresh());
      const [a] = q.choices.map((x) => x.id);
      q = setChoiceText(toggleCorrect(q, a), a, 'Lock it out');
      expect(q.choices[0].text).toBe('Lock it out');
      q = removeChoice(q, a);
      expect(q.correct).toEqual([]);
    });

    it('grades the preview: exactly the right set', () => {
      let q = setMultiple(addChoice(fresh()), true);
      const [a, b] = q.choices.map((x) => x.id);
      q = toggleCorrect(toggleCorrect(q, a), b);
      expect(gradeLocally(q, [b, a])).toBe(true);
      expect(gradeLocally(q, [a])).toBe(false);
      expect(gradeLocally(fresh(), [])).toBe(false);
    });
  });
});
