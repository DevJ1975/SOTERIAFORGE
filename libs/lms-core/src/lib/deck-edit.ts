import type { Background, Block, BlockType, Deck, Slide, Transition } from './builder-api';

/**
 * Pure, immutable edits on a deck for the slide editor. Every function returns a new
 * deck, so the editor's undo history is just a list of earlier decks.
 */

export const DECK_FORMAT = 1;
export const MAX_SLIDES = 200;
export const MAX_BLOCKS_PER_SLIDE = 20;

/** A short random id, valid for the deck format (letters, digits, `-`). */
export function newId(prefix: string): string {
  const bytes = new Uint8Array(6);
  crypto.getRandomValues(bytes);
  return `${prefix}-${Array.from(bytes, (b) => b.toString(36).padStart(2, '0')).join('')}`;
}

export function emptyDeck(): Deck {
  return { format: DECK_FORMAT, slides: [] };
}

export function newSlide(title = ''): Slide {
  return { id: newId('s'), title, layout: 'content', blocks: [] };
}

export function newBlock(type: BlockType): Block {
  const id = newId(type.slice(0, 3));
  switch (type) {
    case 'text':
      return { type, id, text: '' };
    case 'bullets':
      return { type, id, items: [''] };
    case 'picture':
      return { type, id, assetRef: '', alt: '' };
    case 'video':
      return { type, id, url: '' };
    case 'callout':
      return { type, id, tone: 'hazard', text: '' };
    case 'check':
      return { type, id, questionId: '' };
    case 'game':
      return { type, id, gameId: '' };
    case 'acknowledge':
      return { type, id, text: 'I understand and will follow this.' };
  }
}

/** Decks are plain JSON, so a JSON copy is a deep copy. */
function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

function replaceSlide(deck: Deck, slideId: string, fn: (s: Slide) => Slide): Deck {
  return { ...deck, slides: deck.slides.map((s) => (s.id === slideId ? fn(s) : s)) };
}

export function addSlide(deck: Deck, afterId?: string, slide = newSlide()): Deck {
  const at = afterId ? deck.slides.findIndex((s) => s.id === afterId) + 1 : deck.slides.length;
  const slides = [...deck.slides];
  slides.splice(at || deck.slides.length, 0, slide);
  return { ...deck, slides };
}

/** A copy with fresh ids for the slide and its blocks, right after the original. */
export function duplicateSlide(deck: Deck, slideId: string): { deck: Deck; copy: Slide } | null {
  const original = deck.slides.find((s) => s.id === slideId);
  if (!original) return null;
  const copy: Slide = {
    ...clone(original),
    id: newId('s'),
    blocks: original.blocks.map((b) => ({ ...clone(b), id: newId(b.type.slice(0, 3)) })),
  };
  return { deck: addSlide(deck, slideId, copy), copy };
}

export function removeSlide(deck: Deck, slideId: string): Deck {
  return { ...deck, slides: deck.slides.filter((s) => s.id !== slideId) };
}

export function moveSlide(deck: Deck, slideId: string, by: -1 | 1): Deck {
  const from = deck.slides.findIndex((s) => s.id === slideId);
  const to = from + by;
  if (from < 0 || to < 0 || to >= deck.slides.length) return deck;
  const slides = [...deck.slides];
  [slides[from], slides[to]] = [slides[to], slides[from]];
  return { ...deck, slides };
}

export function updateSlide(deck: Deck, slideId: string, patch: Partial<Omit<Slide, 'id'>>): Deck {
  return replaceSlide(deck, slideId, (s) => ({ ...s, ...patch }));
}

export function setTransition(deck: Deck, slideId: string | 'all', transition: Transition): Deck {
  const value = transition === 'none' ? undefined : transition;
  return {
    ...deck,
    slides: deck.slides.map((s) =>
      slideId === 'all' || s.id === slideId ? { ...s, transition: value } : s,
    ),
  };
}

export function setBackground(deck: Deck, slideId: string, background: Background | null): Deck {
  return replaceSlide(deck, slideId, (s) => ({ ...s, background: background ?? undefined }));
}

export function addBlock(deck: Deck, slideId: string, block: Block): Deck {
  return replaceSlide(deck, slideId, (s) => ({ ...s, blocks: [...s.blocks, block] }));
}

export function updateBlock(deck: Deck, slideId: string, block: Block): Deck {
  return replaceSlide(deck, slideId, (s) => ({
    ...s,
    blocks: s.blocks.map((b) => (b.id === block.id ? block : b)),
  }));
}

export function removeBlock(deck: Deck, slideId: string, blockId: string): Deck {
  return replaceSlide(deck, slideId, (s) => ({
    ...s,
    blocks: s.blocks.filter((b) => b.id !== blockId),
  }));
}

export function moveBlock(deck: Deck, slideId: string, blockId: string, by: -1 | 1): Deck {
  return replaceSlide(deck, slideId, (s) => {
    const from = s.blocks.findIndex((b) => b.id === blockId);
    const to = from + by;
    if (from < 0 || to < 0 || to >= s.blocks.length) return s;
    const blocks = [...s.blocks];
    [blocks[from], blocks[to]] = [blocks[to], blocks[from]];
    return { ...s, blocks };
  });
}

/** True for an https Vimeo link the deck rules accept (mirrors forge-deck `video_host`). */
export function isVimeoUrl(url: string): boolean {
  try {
    const u = new URL(url.trim());
    return (
      u.protocol === 'https:' &&
      !u.username &&
      !u.port &&
      ['vimeo.com', 'www.vimeo.com', 'player.vimeo.com'].includes(u.hostname)
    );
  } catch {
    return false;
  }
}

/** Dark or light text for a `#RRGGBB` background, whichever reads better (WCAG luminance). */
export function textColorOn(hex: string): '#111827' | '#ffffff' {
  const m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(hex);
  if (!m) return '#111827';
  const [r, g, b] = m.slice(1).map((h) => {
    const c = parseInt(h, 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  const luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  // Contrast against white vs. near-black; pick the larger.
  return 1.05 / (luminance + 0.05) > (luminance + 0.05) / 0.0627 ? '#ffffff' : '#111827';
}
