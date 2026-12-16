import { NgTemplateOutlet } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';
import { type Block, type Slide, type SlideAnswer, textColorOn } from '@assurance/lms-core';
import { SlideQuestionComponent, type SlideGrader } from './slide-question.component';
import { VideoPlayerComponent } from './video-player.component';

/**
 * One course builder slide, drawn the same way in the editor's canvas, its preview and
 * the learner's player. Layout decides placement; authors never position by pixel.
 *
 * `pictures` maps `asset:<id>` to a signed URL the caller fetched. `clip` is the URL of
 * a video uploaded for this slide: it plays in place of the slide's first video or
 * picture, or after the other blocks when the slide has neither. A slide without a
 * background of its own is drawn on the Forge charcoal stage. In the editor
 * (`editable`) blocks are clickable and empty ones show what to fill in.
 */
@Component({
  selector: 'assurance-slide-view',
  standalone: true,
  imports: [NgTemplateOutlet, VideoPlayerComponent, SlideQuestionComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <ng-template #blockTpl let-b>
      <div
        class="slide__block"
        [class.slide__block--selected]="editable() && b.id === selectedBlockId()"
        [class.slide__block--media]="b.type === 'picture' || b.type === 'video'"
        [attr.tabindex]="editable() ? 0 : null"
        [attr.role]="editable() ? 'button' : null"
        [attr.data-block]="b.id"
        (click)="selectBlock(b.id)"
        (keydown.enter)="selectBlock(b.id)"
      >
        @if (b.id === clipBlockId() && clip(); as clipSrc) {
          <video
            class="slide__clip"
            [src]="clipSrc"
            controls
            playsinline
            loop
            [muted]="true"
            (loadedmetadata)="startClip($event)"
            data-testid="slide-clip"
          ></video>
        } @else {
          @switch (b.type) {
            @case ('text') {
              <p class="slide__text" [class.slide__empty]="!b.text">
                {{ b.text || (editable() ? 'Type your text' : '') }}
              </p>
            }
            @case ('bullets') {
              <ul class="slide__bullets">
                @for (item of b.items; track $index) {
                  <li [class.slide__empty]="!item">
                    {{ item || (editable() ? 'List item' : '') }}
                  </li>
                }
              </ul>
            }
            @case ('picture') {
              @if (pictureUrl(b); as src) {
                <img class="slide__picture" [src]="src" [alt]="b.alt" />
              } @else {
                <div class="slide__placeholder">🖼️ {{ editable() ? 'Choose a picture' : '' }}</div>
              }
            }
            @case ('video') {
              @if (b.url) {
                @if (editable()) {
                  <div class="slide__placeholder">▶️ Vimeo video</div>
                } @else {
                  <assurance-video-player [url]="b.url" />
                }
              } @else {
                <div class="slide__placeholder">▶️ Paste a Vimeo link</div>
              }
            }
            @case ('callout') {
              <div class="slide__callout" [class]="'slide__callout slide__callout--' + b.tone">
                <span aria-hidden="true">{{ toneIcon(b.tone) }}</span>
                <span [class.slide__empty]="!b.text">{{
                  b.text || (editable() ? 'Type the message' : '')
                }}</span>
              </div>
            }
            @case ('check') {
              <div class="slide__placeholder">❓ {{ questionLabel()(b.questionId) }}</div>
            }
            @case ('game') {
              <div class="slide__placeholder">🎮 {{ gameLabel()(b.gameId) }}</div>
            }
            @case ('question') {
              <assurance-slide-question
                [question]="b"
                [editable]="editable()"
                [state]="answers().get(b.id) ?? null"
                [grader]="grader()"
                (answered)="answered.emit($event)"
              />
            }
            @case ('acknowledge') {
              <label class="slide__ack">
                <input type="checkbox" [disabled]="editable()" />
                <span>{{ b.text }}</span>
              </label>
            }
          }
        }
      </div>
    </ng-template>

    <article
      class="slide"
      [class]="'slide slide--' + (slide().layout ?? 'content')"
      [class.slide--split]="!!heroBlock()"
      [class.slide--reflow]="reflow()"
      [style.background-color]="bgColor()"
      [style.background-image]="bgImage()"
      [style.color]="textColor()"
      [attr.aria-label]="slide().title || 'Untitled slide'"
    >
      <div class="slide__main">
        <h2 class="slide__title" [class.slide__empty]="!slide().title">
          {{ slide().title || (editable() ? 'Click to add a title' : '') }}
        </h2>
        <div class="slide__blocks">
          @for (b of mainBlocks(); track b.id) {
            <ng-container
              [ngTemplateOutlet]="blockTpl"
              [ngTemplateOutletContext]="{ $implicit: b }"
            />
          }
          @if (!clipBlockId() && clip(); as clipSrc) {
            <div class="slide__block slide__block--media">
              <video
                class="slide__clip"
                [src]="clipSrc"
                controls
                playsinline
                loop
                [muted]="true"
                (loadedmetadata)="startClip($event)"
                data-testid="slide-clip"
              ></video>
            </div>
          }
        </div>
      </div>
      @if (heroBlock(); as hero) {
        <div class="slide__hero">
          <ng-container
            [ngTemplateOutlet]="blockTpl"
            [ngTemplateOutletContext]="{ $implicit: hero }"
          />
        </div>
      }
    </article>
  `,
  styles: [
    `
      :host {
        display: block;
        container-type: inline-size;
      }
      /* A slide with no background of its own sits on the Forge charcoal stage, the
         same surface as the simulator. An author's colour or picture replaces it. */
      .slide {
        --slide-accent: var(--sf-amber, #f5b82e);
        aspect-ratio: 16 / 9;
        width: 100%;
        box-sizing: border-box;
        padding: 4.5cqw 5cqw;
        background: var(--sf-charcoal, #1b1e23) center / cover no-repeat;
        color: #fff;
        border-radius: var(--slide-radius, 12px);
        display: flex;
        overflow: hidden;
        font-size: 2.1cqw;
        line-height: 1.35;
      }
      /* Text taller than the frame scrolls inside it instead of being cut off. */
      .slide__main {
        flex: 1;
        min-width: 0;
        min-height: 0;
        display: flex;
        flex-direction: column;
        gap: 2cqw;
        overflow-y: auto;
      }
      .slide__title {
        margin: 0;
        font-size: 4.2cqw;
        line-height: 1.1;
        font-weight: 800;
        letter-spacing: -0.01em;
      }
      .slide--title .slide__main {
        justify-content: center;
        text-align: center;
      }
      .slide--title .slide__title {
        font-size: 6cqw;
      }
      .slide__blocks {
        display: flex;
        flex-direction: column;
        gap: 1.6cqw;
      }
      /* Picture-beside-text layouts: the first picture or video fills its half of the
         frame from edge to edge. */
      .slide--split {
        padding: 0;
      }
      .slide--split .slide__main {
        flex: 0 0 46%;
        padding: 4.5cqw 3.5cqw 4.5cqw 5cqw;
      }
      .slide--media_left .slide__main {
        padding: 4.5cqw 5cqw 4.5cqw 3.5cqw;
      }
      .slide__hero {
        flex: 1;
        min-width: 0;
        display: flex;
        align-items: center;
        background: rgb(0 0 0 / 0.25);
      }
      .slide--media_left .slide__hero {
        order: -1;
      }
      .slide__hero .slide__block {
        width: 100%;
        height: 100%;
        border-radius: 0;
        display: flex;
        align-items: center;
        justify-content: center;
      }
      .slide__hero .slide__picture,
      .slide__hero .slide__clip {
        width: 100%;
        height: 100%;
        max-height: none;
        object-fit: cover;
        border-radius: 0;
      }
      .slide__hero assurance-video-player {
        width: 100%;
      }
      .slide__hero .slide__placeholder {
        margin: 3cqw;
        flex: 1;
      }
      .slide--full_media .slide__picture {
        max-height: 100%;
      }
      .slide__block {
        border-radius: 8px;
        outline-offset: 4px;
      }
      .slide__hero .slide__block {
        outline-offset: -4px;
      }
      .slide__block[role='button'] {
        cursor: pointer;
      }
      .slide__block[role='button']:hover {
        outline: 2px dashed var(--sf-flame, #f69a3c);
      }
      .slide__block--selected,
      .slide__block--selected:hover {
        outline: 3px solid var(--sf-ember, #dc481b);
      }
      .slide__text {
        margin: 0;
        white-space: pre-wrap;
      }
      .slide__bullets {
        margin: 0;
        padding: 0;
        list-style: none;
        display: flex;
        flex-direction: column;
        gap: 0.55em;
        text-align: left;
      }
      .slide__bullets li {
        display: grid;
        grid-template-columns: 1.1em 1fr;
      }
      .slide__bullets li::before {
        content: '';
        width: 0.4em;
        height: 0.4em;
        margin-top: 0.5em;
        border-radius: 2px;
        background: var(--slide-accent);
      }
      .slide__picture {
        width: 100%;
        max-height: 30cqw;
        object-fit: contain;
        border-radius: 8px;
      }
      .slide__clip {
        display: block;
        width: 100%;
        max-height: 30cqw;
        border-radius: 8px;
        background: #000;
      }
      .slide--full_media .slide__clip {
        max-height: 100%;
      }
      .slide__placeholder {
        border: 2px dashed currentColor;
        opacity: 0.6;
        border-radius: 8px;
        padding: 2cqw;
        text-align: center;
      }
      .slide__callout {
        display: flex;
        gap: 0.6em;
        padding: 1.2cqw 1.6cqw;
        border-radius: 8px;
        border-left: 0.6cqw solid;
        color: #111827;
        text-align: left;
      }
      .slide__callout--hazard {
        background: #fef3c7;
        border-color: #d97706;
      }
      .slide__callout--tip {
        background: #dbeafe;
        border-color: #2563eb;
      }
      .slide__callout--rule {
        background: #fee2e2;
        border-color: #dc2626;
      }
      .slide__ack {
        display: flex;
        gap: 0.6em;
        align-items: center;
        font-weight: 600;
      }
      .slide__empty {
        opacity: 0.45;
        font-style: italic;
      }
      /* Narrow screens (the learner's phone): the fixed 16:9 frame would shrink the text
         to a few pixels, so the slide stacks, picture first, with text at reading size. */
      @container (max-width: 560px) {
        .slide--reflow {
          aspect-ratio: auto;
          min-height: 56.25cqw;
          flex-direction: column;
          padding: 20px 18px;
          font-size: 1rem;
        }
        .slide--reflow .slide__main {
          flex: none;
          overflow: visible;
          gap: 14px;
        }
        .slide--reflow.slide--title .slide__main {
          flex: 1;
        }
        .slide--reflow .slide__title {
          font-size: 1.5rem;
        }
        .slide--reflow.slide--title .slide__title {
          font-size: 1.75rem;
        }
        .slide--reflow .slide__blocks {
          gap: 12px;
        }
        .slide--reflow.slide--split {
          padding: 0;
        }
        .slide--reflow.slide--split .slide__main {
          flex: none;
          padding: 18px;
        }
        .slide--reflow .slide__hero {
          order: -1;
          flex: none;
          aspect-ratio: 16 / 10;
        }
        .slide--reflow .slide__picture,
        .slide--reflow .slide__clip {
          max-height: none;
        }
        .slide--reflow .slide__callout {
          padding: 10px 12px;
          border-left-width: 4px;
        }
        .slide--reflow .slide__placeholder {
          padding: 14px;
        }
      }
    `,
  ],
})
export class SlideViewComponent {
  readonly slide = input.required<Slide>();
  readonly pictures = input<ReadonlyMap<string, string>>(new Map());
  /** URL of the video uploaded for this slide, if any. */
  readonly clip = input<string | null>(null);
  readonly editable = input(false);
  /** Stack the slide on a narrow screen instead of shrinking the 16:9 frame (the player). */
  readonly reflow = input(false);
  readonly selectedBlockId = input<string | null>(null);
  readonly questionLabel = input<(id: string) => string>((id) =>
    id ? 'Question' : 'Pick a question',
  );
  readonly gameLabel = input<(id: string) => string>((id) => (id ? 'Game' : 'Pick a game'));
  /** The learner's answers so far, by question block id. */
  readonly answers = input<ReadonlyMap<string, SlideAnswer>>(new Map());
  /** Grades question answers; none means the preview grades in the browser. */
  readonly grader = input<SlideGrader | null>(null);
  readonly blockSelected = output<string>();

  /**
   * In the editor a click (or Enter) on a block selects it. For learners it must do
   * nothing at all, and that is why this is a method that returns nothing rather than
   * the old inline `editable() && blockSelected.emit(id)`: when an Angular event
   * binding evaluates to `false`, Angular calls `preventDefault()` on the event. Every
   * click inside a learner's slide was cancelled, so the answers to a question on a
   * slide and the "I understand" box never ticked, and Enter on "Check my answer" did
   * nothing. Keep this returning `void`.
   */
  protected selectBlock(id: string): void {
    if (this.editable()) this.blockSelected.emit(id);
  }
  readonly answered = output<SlideAnswer>();

  protected readonly bgColor = computed(() => {
    const bg = this.slide().background;
    return bg?.kind === 'color' ? bg.color : null;
  });

  protected readonly bgImage = computed(() => {
    const bg = this.slide().background;
    if (bg?.kind !== 'picture') return null;
    const url = this.pictures().get(bg.assetRef);
    if (!url) return null;
    const dim = bg.dim !== false ? 'linear-gradient(rgb(0 0 0 / 0.55), rgb(0 0 0 / 0.55)), ' : '';
    return `${dim}url("${url.replace(/"/g, '%22')}")`;
  });

  protected readonly textColor = computed(() => {
    const bg = this.slide().background;
    if (bg?.kind === 'color') return textColorOn(bg.color);
    if (bg?.kind === 'picture') return bg.dim !== false ? '#ffffff' : null;
    return null;
  });

  /** The block the uploaded clip stands in for: the first video, else the first picture. */
  protected readonly clipBlockId = computed(() => {
    if (!this.clip()) return null;
    const blocks = this.slide().blocks;
    return (
      (blocks.find((b) => b.type === 'video') ?? blocks.find((b) => b.type === 'picture'))?.id ??
      null
    );
  });

  /**
   * In the picture-beside-text layouts the first picture or video fills its half of the
   * frame; every other block stays in the text column.
   */
  protected readonly heroBlock = computed(() => {
    const layout = this.slide().layout;
    if (layout !== 'media_left' && layout !== 'media_right') return null;
    const blocks = this.slide().blocks;
    const clipId = this.clipBlockId();
    return (
      (clipId ? blocks.find((b) => b.id === clipId) : null) ??
      blocks.find((b) => b.type === 'picture' || b.type === 'video') ??
      null
    );
  });

  protected readonly mainBlocks = computed(() => {
    const hero = this.heroBlock();
    return hero ? this.slide().blocks.filter((b) => b.id !== hero.id) : this.slide().blocks;
  });

  /** Learners see the clip moving straight away. It is muted, so browsers allow that. */
  protected startClip(event: Event): void {
    if (this.editable()) return;
    const video = event.target as HTMLVideoElement;
    video.muted = true;
    void video.play().catch(() => undefined);
  }

  protected pictureUrl(b: Extract<Block, { type: 'picture' }>): string | null {
    return b.assetRef ? (this.pictures().get(b.assetRef) ?? null) : null;
  }

  protected toneIcon(tone: string): string {
    return tone === 'hazard' ? '⚠️' : tone === 'rule' ? '⛔' : '💡';
  }
}
