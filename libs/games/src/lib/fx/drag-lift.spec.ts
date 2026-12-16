import { startDragLift } from './drag-lift';

/** jsdom has no PointerEvent; a MouseEvent with the pointer type names does the job. */
function pointer(type: string, x: number, y: number): PointerEvent {
  return new MouseEvent(type, { clientX: x, clientY: y, button: 0, bubbles: true }) as PointerEvent;
}

describe('startDragLift', () => {
  let card: HTMLButtonElement;
  let zone: HTMLDivElement;

  beforeEach(() => {
    document.body.innerHTML = '';
    zone = document.createElement('div');
    zone.setAttribute('data-drop-zone', 'bucket-1');
    card = document.createElement('button');
    card.textContent = 'Forks';
    document.body.append(card, zone);
    // jsdom does no layout: say the pointer is over the zone past x = 100.
    document.elementFromPoint = ((x: number) => (x > 100 ? zone : null)) as never;
    window.matchMedia = jest.fn().mockReturnValue({ matches: true }) as never; // reduced motion
  });

  it('a tap stays a tap: no lift, no drop, the click goes through', () => {
    const handlers = { onLift: jest.fn(), onDrop: jest.fn() };
    startDragLift(pointer('pointerdown', 10, 10), card, handlers);
    window.dispatchEvent(pointer('pointermove', 12, 11));
    window.dispatchEvent(pointer('pointerup', 12, 11));
    expect(handlers.onLift).not.toHaveBeenCalled();
    expect(handlers.onDrop).not.toHaveBeenCalled();
    const clicked = jest.fn();
    card.addEventListener('click', clicked);
    card.click();
    expect(clicked).toHaveBeenCalled();
  });

  it('lifts a copy, reports the zone under the pointer and drops into it', () => {
    const handlers = { onLift: jest.fn(), onOver: jest.fn(), onDrop: jest.fn(() => true) };
    startDragLift(pointer('pointerdown', 10, 10), card, handlers);
    window.dispatchEvent(pointer('pointermove', 60, 10));
    expect(handlers.onLift).toHaveBeenCalledTimes(1);
    expect(card.classList).toContain('fx-lifted');
    expect(document.querySelectorAll('button').length).toBe(2); // the floating copy
    window.dispatchEvent(pointer('pointermove', 150, 10));
    expect(handlers.onOver).toHaveBeenLastCalledWith('bucket-1');
    window.dispatchEvent(pointer('pointerup', 150, 10));
    expect(handlers.onDrop).toHaveBeenCalledWith('bucket-1', { x: 150, y: 10 });
    expect(document.querySelectorAll('button').length).toBe(1);
    expect(card.classList).not.toContain('fx-lifted');
  });

  it('Escape cancels the drag without dropping', () => {
    const handlers = { onDrop: jest.fn(() => true), onCancel: jest.fn() };
    startDragLift(pointer('pointerdown', 10, 10), card, handlers);
    window.dispatchEvent(pointer('pointermove', 150, 10));
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    expect(handlers.onDrop).not.toHaveBeenCalled();
    expect(handlers.onCancel).toHaveBeenCalled();
  });
});
