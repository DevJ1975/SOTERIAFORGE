import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { startDragLift } from '@assurance/games';
import { SfxService } from '@assurance/sfx';

/** A matching item's picture, already resolved to a URL the browser can load. */
export interface ShownPicture {
  url: string;
  alt: string;
}

/**
 * Photo drag-and-drop for a matching question: each left-hand item is a photo with an
 * empty slot under it, and the right-hand items are word (or picture) tiles to drop on
 * the slots. Built for learners who read little: they match a word they hear (the
 * Listen button reads every tile) to a picture they recognise.
 *
 * Dragging uses the games' finger-friendly drag (`startDragLift` in libs/games: lift,
 * tilt, works on iPhone and iPad where native HTML drag never fires) and the same
 * pickup and snap sounds as the sort board. Dragging is never the only way: tap a
 * tile, then tap a photo, which is how keyboards, switches and screen readers play. The answer is the usual "left:right" pairs, graded
 * by the server like any matching question.
 */
@Component({
  selector: 'assurance-picture-match',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p class="pm__help" [id]="'pm-help-' + questionId()">
      Drag each word onto its picture. Or tap a word, then tap the picture.
    </p>
    <ul class="pm__tiles" role="list" [attr.aria-describedby]="'pm-help-' + questionId()">
      @for (item of right(); track item) {
        <li>
          <button
            type="button"
            class="pm__tile"
            [class.pm__tile--picked]="picked() === item"
            [attr.aria-pressed]="picked() === item"
            [disabled]="disabled()"
            (pointerdown)="lift($event, item)"
            (click)="pick(item)"
          >
            @if (pictureFor(item); as pic) {
              <img class="pm__tile-img" [src]="pic.url" alt="" />
            }
            <span>{{ item }}</span>
          </button>
        </li>
      }
    </ul>
    <p class="pm__sr" aria-live="polite">{{ announce() }}</p>
    <ul class="pm__photos" role="list">
      @for (item of left(); track item; let k = $index) {
        <li
          class="pm__photo"
          [class.pm__photo--over]="over() === item"
          [class.is-correct]="mark() === true"
          [class.is-wrong]="mark() === false"
          [attr.data-drop-zone]="zoneId(item)"
        >
          <button
            type="button"
            class="pm__target"
            [disabled]="disabled()"
            [attr.aria-label]="targetLabel(item)"
            (click)="placeOn(item)"
          >
            @if (pictureFor(item); as pic) {
              <img class="pm__photo-img" [src]="pic.url" [alt]="pic.alt" />
            } @else {
              <span class="pm__photo-text">{{ item }}</span>
            }
            <span class="pm__slot" [class.pm__slot--filled]="!!value()[item]">
              {{ value()[item] || 'Drop a word here' }}
            </span>
          </button>
          @if (value()[item] && !disabled()) {
            <button type="button" class="pm__clear" (click)="clear(item)">
              Remove <span class="pm__sr">{{ value()[item] }} from picture {{ k + 1 }}</span>
            </button>
          }
        </li>
      }
    </ul>
  `,
  styles: [
    `
      .pm__help {
        margin: 0 0 var(--sf-space-2, 0.5rem);
        font-size: var(--sf-text-sm, 0.9rem);
      }
      .pm__tiles,
      .pm__photos {
        list-style: none;
        margin: 0;
        padding: 0;
        display: flex;
        flex-wrap: wrap;
        gap: var(--sf-space-2, 0.5rem);
      }
      .pm__tiles {
        margin-bottom: var(--sf-space-3, 0.75rem);
      }
      .pm__tile {
        display: inline-flex;
        align-items: center;
        gap: 0.5rem;
        min-height: 48px;
        padding: 0.25rem 0.9rem;
        border: 2px solid var(--sf-line, #d9d4cc);
        border-radius: var(--sf-radius-md, 10px);
        background: var(--sf-surface, #fff);
        color: var(--sf-ink, #1d1b18);
        font: inherit;
        font-weight: 600;
        cursor: grab;
        touch-action: none;
      }
      .pm__tile--picked {
        border-color: var(--sf-ember, #dc481b);
        box-shadow: 0 0 0 3px rgba(220, 72, 27, 0.25);
      }
      .pm__tile-img {
        width: 40px;
        height: 40px;
        object-fit: contain;
      }
      .pm__photo {
        flex: 1 1 10rem;
        max-width: 14rem;
        display: flex;
        flex-direction: column;
        gap: 0.25rem;
        border: 2px solid var(--sf-line, #d9d4cc);
        border-radius: var(--sf-radius-md, 10px);
        padding: 0.4rem;
        background: var(--sf-surface, #fff);
      }
      .pm__photo--over {
        border-color: var(--sf-ember, #dc481b);
        border-style: dashed;
      }
      .pm__photo.is-correct {
        border-color: var(--sf-success, #1f7a4d);
      }
      .pm__photo.is-wrong {
        border-color: var(--sf-danger, #b42318);
      }
      .pm__target {
        display: flex;
        flex-direction: column;
        gap: 0.4rem;
        width: 100%;
        padding: 0;
        border: 0;
        background: none;
        font: inherit;
        color: inherit;
        cursor: pointer;
      }
      .pm__photo-img {
        width: 100%;
        aspect-ratio: 4 / 3;
        object-fit: cover;
        border-radius: var(--sf-radius-sm, 6px);
      }
      .pm__photo-text {
        min-height: 4rem;
        display: grid;
        place-items: center;
        font-weight: 600;
      }
      .pm__slot {
        min-height: 48px;
        display: grid;
        place-items: center;
        border: 2px dashed var(--sf-line, #d9d4cc);
        border-radius: var(--sf-radius-sm, 6px);
        color: var(--sf-muted, #6b655c);
        font-size: var(--sf-text-sm, 0.9rem);
      }
      .pm__slot--filled {
        border-style: solid;
        border-color: var(--sf-ember, #dc481b);
        color: var(--sf-ink, #1d1b18);
        font-weight: 600;
        font-size: inherit;
      }
      .pm__clear {
        min-height: 44px;
        border: 0;
        background: none;
        color: var(--sf-ink-2, #4a453e);
        text-decoration: underline;
        font: inherit;
        cursor: pointer;
      }
      .pm__tile:focus-visible,
      .pm__target:focus-visible,
      .pm__clear:focus-visible {
        outline: 3px solid rgba(220, 72, 27, 0.45);
        outline-offset: 2px;
      }
      .pm__sr {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip-path: inset(50%);
        white-space: nowrap;
      }
    `,
  ],
})
export class PictureMatchComponent {
  readonly questionId = input.required<string>();
  readonly left = input.required<readonly string[]>();
  readonly right = input.required<readonly string[]>();
  /** Pictures by item text. */
  readonly pictures = input<Readonly<Record<string, ShownPicture>>>({});
  /** The learner's matches so far: left item -> right item. */
  readonly value = input<Readonly<Record<string, string>>>({});
  readonly disabled = input(false);
  /** Graded right (true), wrong (false), or not yet (null). */
  readonly mark = input<boolean | null>(null);
  /** A match made (`right` set) or removed (`right` empty). */
  readonly changed = output<{ left: string; right: string }>();

  private readonly sfx = inject(SfxService);
  readonly picked = signal<string | null>(null);
  readonly over = signal<string | null>(null);
  readonly announce = signal('');
  private readonly positions = computed(
    () => new Map(this.left().map((item, i) => [item, i + 1] as const)),
  );

  pictureFor(item: string): ShownPicture | null {
    return this.pictures()[item] ?? null;
  }

  /** "Picture 2: a skull and crossbones. Matched with Toxic." for screen readers. */
  targetLabel(item: string): string {
    const pic = this.pictureFor(item);
    const name = `Picture ${this.positions().get(item)}: ${pic ? pic.alt : item}.`;
    const chosen = this.value()[item];
    if (chosen) return `${name} Matched with ${chosen}.`;
    return this.picked() ? `${name} Place ${this.picked()} here.` : `${name} Empty.`;
  }

  pick(item: string): void {
    this.picked.set(this.picked() === item ? null : item);
    if (this.picked()) this.announce.set(`${item} picked. Now choose its picture.`);
  }

  placeOn(target: string): void {
    const item = this.picked();
    if (!item) {
      this.announce.set('Pick a word first, then choose its picture.');
      return;
    }
    this.assign(target, item);
  }

  clear(target: string): void {
    this.changed.emit({ left: target, right: '' });
    this.announce.set(`Picture ${this.positions().get(target)} is empty again.`);
  }

  /** Drop-zone ids are scoped to the question, so two picture boards never mix. */
  zoneId(item: string): string {
    return `${this.questionId()}::${item}`;
  }

  /** A press on a word tile: a drag if the finger moves, else a tap (see `pick`). */
  lift(event: PointerEvent, item: string): void {
    if (this.disabled()) return;
    const prefix = `${this.questionId()}::`;
    startDragLift(event, event.currentTarget as HTMLElement, {
      onLift: () => this.sfx.play('pickup', { vary: 0.05 }),
      onOver: (zone) => this.over.set(zone?.startsWith(prefix) ? zone.slice(prefix.length) : null),
      onDrop: (zone) => {
        this.over.set(null);
        const target = zone?.startsWith(prefix) ? zone.slice(prefix.length) : null;
        if (!target || !this.left().includes(target)) return false;
        this.assign(target, item);
        this.sfx.play('snap', { volume: 0.6 });
        return true;
      },
      onCancel: () => this.over.set(null),
    });
  }

  private assign(target: string, item: string): void {
    this.changed.emit({ left: target, right: item });
    this.picked.set(null);
    this.announce.set(`${item} placed on picture ${this.positions().get(target)}.`);
  }
}
