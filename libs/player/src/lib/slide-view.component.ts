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
 * picture, or after the other blocks when the slide has neither. In the editor
 * (`editable`) blocks are clickable and empty ones show what to fill in.
 */
@Component({
  selector: 'assurance-slide-view',
  standalone: true,
  imports: [VideoPlayerComponent, SlideQuestionComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <article
      class="slide"
      [class]="'slide slide--' + (slide().layout ?? 'content')"
      [style.background-color]="bgColor()"
      [style.background-image]="bgImage()"
      [style.color]="textColor()"
      [attr.aria-label]="slide().title || 'Untitled slide'"
    >
      <h2 class="slide__title" [class.slide__empty]="!slide().title">
        {{ slide().title || (editable() ? 'Click to add a title' : '') }}
      </h2>
      <div class="slide__blocks">
        @for (b of slide().blocks; track b.id) {
          <div
            class="slide__block"
            [class.slide__block--selected]="editable() && b.id === selectedBlockId()"
            [class.slide__block--media]="b.type === 'picture' || b.type === 'video'"
            [attr.tabindex]="editable() ? 0 : null"
            [attr.role]="editable() ? 'button' : null"
            [attr.data-block]="b.id"
            (click)="editable() && blockSelected.emit(b.id)"
            (keydown.enter)="editable() && blockSelected.emit(b.id)"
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
                    <div class="slide__placeholder">
                      🖼️ {{ editable() ? 'Choose a picture' : '' }}
                    </div>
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
    </article>
  `,
  styles: [
    `
      :host {
        display: block;
        container-type: inline-size;
      }
      .slide {
        aspect-ratio: 16 / 9;
        width: 100%;
        box-sizing: border-box;
        padding: 4.5cqw 5cqw;
        background: var(--forge-surface, #ffffff) center / cover no-repeat;
        color: #111827;
        border-radius: 12px;
        display: flex;
        flex-direction: column;
        gap: 2cqw;
        overflow: hidden;
        font-size: 2.1cqw;
      }
      .slide__title {
        margin: 0;
        font-size: 4.2cqw;
        line-height: 1.15;
      }
      .slide--title {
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
        min-height: 0;
        flex: 1;
      }
      .slide--media_left .slide__blocks,
      .slide--media_right .slide__blocks {
        display: grid;
        grid-template-columns: 1fr 1fr;
        align-content: start;
      }
      .slide--media_right .slide__block--media {
        order: 2;
      }
      .slide--full_media .slide__picture {
        max-height: 100%;
      }
      .slide__block {
        border-radius: 8px;
        outline-offset: 4px;
      }
      .slide__block[role='button'] {
        cursor: pointer;
      }
      .slide__block[role='button']:hover {
        outline: 2px dashed rgb(59 130 246 / 0.5);
      }
      .slide__block--selected,
      .slide__block--selected:hover {
        outline: 3px solid #2563eb;
      }
      .slide__text {
        margin: 0;
        white-space: pre-wrap;
      }
      .slide__bullets {
        margin: 0;
        padding-left: 1.4em;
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
    `,
  ],
})
export class SlideViewComponent {
  readonly slide = input.required<Slide>();
  readonly pictures = input<ReadonlyMap<string, string>>(new Map());
  /** URL of the video uploaded for this slide, if any. */
  readonly clip = input<string | null>(null);
  readonly editable = input(false);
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
