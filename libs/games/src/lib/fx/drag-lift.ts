import { prefersReducedMotion } from './motion';

/** What the game wants to hear about while a card is being dragged. */
export interface DragLiftHandlers {
  /** The drag really started (the pointer moved past the threshold). */
  onLift?(): void;
  /** The drop zone under the pointer changed (`null`: over nothing). */
  onOver?(zone: string | null): void;
  /**
   * The card was let go over `zone` (`null`: over nothing). Return true if the game
   * took it; false sends the card flying back to where it came from.
   */
  onDrop(zone: string | null, at: { x: number; y: number }): boolean;
  /** The drag ended without a drop (Escape, or let go over nothing). */
  onCancel?(): void;
}

/** The attribute that marks a drop zone; its value is the zone's id. */
export const DROP_ZONE_ATTR = 'data-drop-zone';

/** Pixels the pointer must travel before a press becomes a drag (so taps stay taps). */
const THRESHOLD = 6;

/**
 * Pointer-event drag and drop for the card games: one code path for mouse, finger
 * and pen. Native HTML drag and drop never fires for touch on iPhone and iPad, and
 * its ghost image can't be styled, which is why the games use this instead.
 *
 * On a press it waits until the pointer has moved a few pixels (a plain tap stays a
 * click, which keeps the select-then-place way of playing working). Then it lifts a
 * copy of the card into a floating layer that follows the pointer, scaled up with a
 * deep shadow and tilted by how fast it's moving, like a real card in the hand. The
 * original stays put, dimmed, as a placeholder. Zones are found under the pointer
 * by the `data-drop-zone` attribute.
 *
 * Call it from the card's (pointerdown). Everything it adds is removed when the
 * drag ends.
 */
export function startDragLift(
  event: PointerEvent,
  source: HTMLElement,
  handlers: DragLiftHandlers,
): void {
  // Left button, a finger or a pen only; and never while another drag is going.
  if (event.button !== 0 || active) return;
  const reduce = prefersReducedMotion();
  const startX = event.clientX;
  const startY = event.clientY;
  const rect = source.getBoundingClientRect();
  const grabX = startX - rect.left;
  const grabY = startY - rect.top;
  let ghost: HTMLElement | null = null;
  let zone: string | null = null;
  let x = startX;
  let y = startY;
  let tilt = 0;
  let lastX = startX;
  let raf = 0;
  let scrollRaf = 0;
  active = true;

  const begin = () => {
    ghost = source.cloneNode(true) as HTMLElement;
    ghost.removeAttribute('id');
    ghost.setAttribute('aria-hidden', 'true');
    ghost.querySelectorAll('[id]').forEach((n) => n.removeAttribute('id'));
    Object.assign(ghost.style, {
      position: 'fixed',
      left: '0',
      top: '0',
      width: `${rect.width}px`,
      height: `${rect.height}px`,
      margin: '0',
      zIndex: '2147482000',
      pointerEvents: 'none',
      willChange: 'transform',
      transition: reduce ? 'none' : 'box-shadow 160ms ease',
      boxShadow: '0 18px 38px rgba(27,30,35,0.28), 0 4px 10px rgba(27,30,35,0.18)',
      cursor: 'grabbing',
    } satisfies Partial<CSSStyleDeclaration>);
    document.body.appendChild(ghost);
    source.classList.add('fx-lifted');
    // No text selection and a closed hand everywhere while a card is in the air.
    const root = document.documentElement.style;
    root.userSelect = 'none';
    root.webkitUserSelect = 'none';
    root.cursor = 'grabbing';
    handlers.onLift?.();
    paint();
  };

  const paint = () => {
    raf = 0;
    if (!ghost) return;
    // Tilt toward the direction of travel and settle back when the hand stops: a
    // spring on the horizontal speed.
    const target = reduce ? 0 : Math.max(-14, Math.min(14, (x - lastX) * 0.9));
    tilt += (target - tilt) * 0.25;
    lastX = x;
    // Wide things (a whole quiz row) lift less, or they'd spill past the page.
    const lift = reduce ? 1 : rect.width > 360 ? 1.02 : 1.06;
    ghost.style.transform =
      `translate3d(${x - grabX}px, ${y - grabY}px, 0) ` +
      `rotate(${tilt.toFixed(2)}deg) scale(${lift})`;
    if (!reduce && Math.abs(tilt) > 0.05) raf = requestAnimationFrame(paint);
  };

  const schedule = () => {
    if (!raf) raf = requestAnimationFrame(paint);
  };

  const zoneAt = (px: number, py: number): string | null => {
    const hit = document.elementFromPoint(px, py);
    const z = hit?.closest(`[${DROP_ZONE_ATTR}]`);
    return z ? z.getAttribute(DROP_ZONE_ATTR) : null;
  };

  /**
   * On a phone the box a card belongs in is often below the fold. Holding the card
   * near the top or bottom edge scrolls the page, faster the closer to the edge, the
   * way native lists do.
   */
  const autoScroll = () => {
    scrollRaf = 0;
    if (!ghost) return;
    const edge = Math.min(90, window.innerHeight * 0.14);
    let dy = 0;
    if (y < edge) dy = -Math.ceil(((edge - y) / edge) * 18);
    else if (y > window.innerHeight - edge) {
      dy = Math.ceil(((y - (window.innerHeight - edge)) / edge) * 18);
    }
    if (!dy) return;
    const before = window.scrollY;
    window.scrollBy(0, dy);
    if (window.scrollY !== before) {
      const z = zoneAt(x, y);
      if (z !== zone) {
        zone = z;
        handlers.onOver?.(zone);
      }
    }
    scrollRaf = requestAnimationFrame(autoScroll);
  };

  const move = (e: PointerEvent) => {
    x = e.clientX;
    y = e.clientY;
    if (!ghost) {
      if (Math.hypot(x - startX, y - startY) < THRESHOLD) return;
      begin();
    }
    e.preventDefault();
    const z = zoneAt(x, y);
    if (z !== zone) {
      zone = z;
      handlers.onOver?.(zone);
    }
    schedule();
    if (!scrollRaf) scrollRaf = requestAnimationFrame(autoScroll);
  };

  const finish = (dropped: boolean) => {
    window.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', up);
    window.removeEventListener('pointercancel', cancel);
    window.removeEventListener('keydown', key, true);
    if (raf) cancelAnimationFrame(raf);
    if (scrollRaf) cancelAnimationFrame(scrollRaf);
    scrollRaf = 0;
    const root = document.documentElement.style;
    root.userSelect = '';
    root.webkitUserSelect = '';
    root.cursor = '';
    active = false;
    if (!ghost) return; // it was a tap: let the click through untouched
    // The browser follows a drag's pointerup with a click on the card; swallow it
    // so the drag doesn't also select the card.
    swallowNextClick();
    const g = ghost;
    ghost = null;
    if (zone !== null) handlers.onOver?.(null);
    const accepted = dropped && handlers.onDrop(zone, { x, y });
    if (accepted || reduce) {
      g.remove();
      source.classList.remove('fx-lifted');
      if (!accepted) handlers.onCancel?.();
      return;
    }
    // Not taken: glide back home, then hand the card back.
    handlers.onCancel?.();
    g.style.transition = 'transform 240ms cubic-bezier(.2,.8,.2,1), box-shadow 240ms ease';
    g.style.transform = `translate3d(${rect.left}px, ${rect.top}px, 0) rotate(0deg) scale(1)`;
    g.style.boxShadow = '0 2px 0 rgba(27,30,35,0.1)';
    window.setTimeout(() => {
      g.remove();
      source.classList.remove('fx-lifted');
    }, 250);
  };

  const up = () => finish(true);
  const cancel = () => finish(false);
  const key = (e: KeyboardEvent) => {
    if (e.key === 'Escape') {
      e.preventDefault();
      finish(false);
    }
  };

  window.addEventListener('pointermove', move, { passive: false });
  window.addEventListener('pointerup', up);
  window.addEventListener('pointercancel', cancel);
  window.addEventListener('keydown', key, true);
}

/** One drag at a time (two fingers on two cards would confuse everyone). */
let active = false;

function swallowNextClick(): void {
  const stop = (e: Event) => {
    e.stopPropagation();
    e.preventDefault();
  };
  window.addEventListener('click', stop, { capture: true, once: true });
  // If no click comes (it was cancelled), don't eat the learner's next real click.
  window.setTimeout(() => window.removeEventListener('click', stop, true), 0);
}
