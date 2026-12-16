import { ComponentFixture, TestBed } from '@angular/core/testing';
import { SfxService } from '@assurance/sfx';
import type { DragLiftHandlers } from '@assurance/games';
import { PictureMatchComponent } from './picture-match.component';

// The drag itself (lift, ghost, pointer tracking) is libs/games' startDragLift, tested
// there. Here we catch the handlers it is given and play the drop.
let handlers: DragLiftHandlers | null = null;
jest.mock('@assurance/games', () => ({
  startDragLift: (_e: unknown, _el: unknown, h: DragLiftHandlers) => (handlers = h),
}));

describe('PictureMatchComponent', () => {
  let fixture: ComponentFixture<PictureMatchComponent>;
  let changes: Array<{ left: string; right: string }>;
  const el = (): HTMLElement => fixture.nativeElement;

  beforeEach(() => {
    changes = [];
    handlers = null;
    TestBed.configureTestingModule({
      providers: [{ provide: SfxService, useValue: { play: jest.fn(), preload: jest.fn() } }],
    });
    fixture = TestBed.createComponent(PictureMatchComponent);
    fixture.componentRef.setInput('questionId', 'signs');
    fixture.componentRef.setInput('left', ['Flame', 'Skull']);
    fixture.componentRef.setInput('right', ['Toxic', 'Flammable']);
    fixture.componentRef.setInput('pictures', {
      Flame: { url: 'https://x/flame.png', alt: 'Pictogram: a flame' },
      Skull: { url: 'https://x/skull.png', alt: 'Pictogram: skull and crossbones' },
    });
    fixture.componentInstance.changed.subscribe((c) => changes.push(c));
    fixture.detectChanges();
  });

  it('shows each photo with its description and an empty slot', () => {
    const imgs = el().querySelectorAll<HTMLImageElement>('.pm__photo-img');
    expect([...imgs].map((i) => i.alt)).toEqual([
      'Pictogram: a flame',
      'Pictogram: skull and crossbones',
    ]);
    expect(el().querySelectorAll('.pm__slot--filled')).toHaveLength(0);
  });

  it('tap a word, then tap a picture: no dragging needed', () => {
    el().querySelectorAll<HTMLButtonElement>('.pm__tile')[0].click(); // Toxic
    fixture.detectChanges();
    expect(el().querySelector('.pm__tile')?.getAttribute('aria-pressed')).toBe('true');
    el().querySelectorAll<HTMLButtonElement>('.pm__target')[1].click(); // Skull
    expect(changes).toEqual([{ left: 'Skull', right: 'Toxic' }]);
  });

  function press(tile: number): void {
    const el2 = el().querySelectorAll<HTMLButtonElement>('.pm__tile')[tile];
    el2.dispatchEvent(new Event('pointerdown'));
  }

  it('a word dragged onto a photo matches them', () => {
    press(1); // Flammable
    expect(el().querySelectorAll('[data-drop-zone]')[0].getAttribute('data-drop-zone')).toBe(
      'signs::Flame',
    );
    expect(handlers?.onDrop('signs::Flame', { x: 0, y: 0 })).toBe(true);
    expect(changes).toEqual([{ left: 'Flame', right: 'Flammable' }]);
  });

  it('a drop anywhere else (or on another question) flies back', () => {
    press(0);
    expect(handlers?.onDrop(null, { x: 0, y: 0 })).toBe(false);
    expect(handlers?.onDrop('other::Flame', { x: 0, y: 0 })).toBe(false);
    expect(changes).toEqual([]);
  });

  it('says what each picture holds for screen readers, and can be emptied', () => {
    fixture.componentRef.setInput('value', { Flame: 'Flammable' });
    fixture.detectChanges();
    const target = el().querySelectorAll('.pm__target')[0];
    expect(target.getAttribute('aria-label')).toBe(
      'Picture 1: Pictogram: a flame. Matched with Flammable.',
    );
    (el().querySelector<HTMLButtonElement>('.pm__clear') as HTMLButtonElement).click();
    expect(changes).toEqual([{ left: 'Flame', right: '' }]);
  });
});
