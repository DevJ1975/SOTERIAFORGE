import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
  input,
  signal,
} from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import {
  type ApiGame,
  type ApiLesson,
  AuthoringApi,
  type Background,
  type Block,
  type BlockType,
  BuilderApi,
  type Deck,
  type DeckIssue,
  type DeckStats,
  type Layout,
  type NarrationVoice,
  type QuestionBlock,
  type Slide,
  type Tone,
  type Transition,
  addBlock,
  addChoice,
  addSlide,
  authoringErrorMessage,
  duplicateSlide,
  emptyDeck,
  isVimeoUrl,
  moveBlock,
  moveSlide,
  newBlock,
  newSlide,
  removeBlock,
  removeChoice,
  removeSlide,
  setBackground,
  setChoiceText,
  setMultiple,
  setTransition,
  shrinkPicture,
  toggleCorrect,
  updateBlock,
  updateSlide,
  MAX_BLOCKS_PER_SLIDE,
  MAX_CHOICES,
  MAX_SLIDES,
} from '@assurance/lms-core';
import { SlideDeckPlayerComponent, SlideViewComponent } from '@assurance/player';

type SaveState = 'saved' | 'unsaved' | 'saving' | 'error' | 'conflict';
type Panel = 'add' | 'block' | 'design' | 'voice' | 'publish';

interface Tile {
  type: BlockType;
  icon: string;
  label: string;
  hint: string;
}

const TILES: Tile[] = [
  { type: 'text', icon: '📝', label: 'Text', hint: 'A sentence or paragraph' },
  { type: 'bullets', icon: '📋', label: 'List', hint: 'Short points, one per line' },
  { type: 'picture', icon: '🖼️', label: 'Picture', hint: 'From your computer' },
  { type: 'video', icon: '▶️', label: 'Video', hint: 'Paste a Vimeo link' },
  { type: 'callout', icon: '⚠️', label: 'Warning or tip', hint: 'Make one point stand out' },
  { type: 'question', icon: '❓', label: 'Question', hint: 'Ask it on the slide, earn XP' },
  { type: 'check', icon: '📚', label: 'Quiz question', hint: 'One from the lesson quiz' },
  { type: 'game', icon: '🎮', label: 'Game', hint: 'One of your games' },
  { type: 'acknowledge', icon: '✅', label: 'I understand', hint: 'Learner ticks to agree' },
];

const TRANSITIONS: { value: Transition; label: string }[] = [
  { value: 'none', label: 'None' },
  { value: 'fade', label: 'Fade' },
  { value: 'slide', label: 'Slide in' },
  { value: 'zoom', label: 'Zoom' },
  { value: 'wipe', label: 'Wipe' },
];

const LAYOUTS: { value: Layout; label: string }[] = [
  { value: 'title', label: 'Title slide' },
  { value: 'content', label: 'Title and content' },
  { value: 'media_left', label: 'Picture on the left' },
  { value: 'media_right', label: 'Picture on the right' },
  { value: 'full_media', label: 'Big picture or video' },
];

/** Background swatches: brand-safe, each readable with dark or light text. */
const SWATCHES = [
  '#FFFFFF',
  '#F1F5F9',
  '#FEF3C7',
  '#DCFCE7',
  '#DBEAFE',
  '#0B3D5C',
  '#1F2937',
  '#7F1D1D',
];

const SAVE_DELAY_MS = 1200;
const HISTORY_LIMIT = 100;
/** The assets API takes files up to this size. */
const MAX_CLIP_MB = 100;

/**
 * The course builder: a tenant's staff build a narrated slide lesson. Every change is
 * saved on its own a moment later; the server re-checks the deck with the same Rust
 * rules (`forge-deck`) and returns the publish checklist with each save.
 */
@Component({
  selector: 'assurance-admin-slide-builder',
  standalone: true,
  imports: [FormsModule, RouterLink, SlideViewComponent, SlideDeckPlayerComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="sb">
      <header class="sb__top">
        <a class="sb__back" [routerLink]="['/courses', id()]">← Back to course</a>
        <h1 class="sb__lesson">{{ lesson()?.title ?? 'Slide lesson' }}</h1>
        <span class="sb__save" [class]="'sb__save sb__save--' + saveState()" aria-live="polite">
          {{ saveLabel() }}
        </span>
        <button
          type="button"
          class="sb__tool"
          (click)="undo()"
          [disabled]="!canUndo()"
          title="Undo (Ctrl+Z)"
        >
          ↶ Undo
        </button>
        <button
          type="button"
          class="sb__tool"
          (click)="redo()"
          [disabled]="!canRedo()"
          title="Redo"
        >
          ↷ Redo
        </button>
        <button
          type="button"
          class="sb__tool"
          (click)="previewing.set(true)"
          [disabled]="!deck().slides.length"
        >
          👁 Preview
        </button>
        <button
          type="button"
          class="sb__publish"
          data-testid="open-publish"
          (click)="panel.set('publish')"
        >
          Publish
          @if (blockers().length) {
            <span class="sb__badge">{{ blockers().length }}</span>
          }
        </button>
      </header>

      @if (loadError()) {
        <p class="sb__error" role="alert">{{ loadError() }}</p>
      } @else if (saveState() === 'conflict') {
        <p class="sb__error" role="alert">
          Someone else saved this lesson while you were working.
          <button type="button" (click)="reload()">Load their version</button>
        </p>
      } @else if (saveError()) {
        <p class="sb__error" role="alert">{{ saveError() }}</p>
      }

      @if (loaded()) {
        <div class="sb__body">
          <!-- 1. Slides -->
          <nav class="sb__rail" aria-label="Slides">
            <ol>
              @for (s of deck().slides; track s.id; let i = $index) {
                <li>
                  <button
                    type="button"
                    class="sb__thumb"
                    [class.sb__thumb--on]="s.id === slideId()"
                    [class.sb__thumb--hidden]="s.hidden"
                    [attr.aria-current]="s.id === slideId() ? 'true' : null"
                    (click)="selectSlide(s.id)"
                  >
                    <span class="sb__num">{{ i + 1 }}</span>
                    <span class="sb__thumb-title">{{ s.title || 'Untitled' }}</span>
                    @if (issueCount(s.id); as n) {
                      <span class="sb__dot" [title]="n + ' to fix'">{{ n }}</span>
                    }
                  </button>
                </li>
              }
            </ol>
            <button
              type="button"
              class="sb__add-slide"
              data-testid="add-slide"
              (click)="onAddSlide()"
              [disabled]="deck().slides.length >= maxSlides"
            >
              ＋ Add slide
            </button>
          </nav>

          <!-- 2. The slide -->
          <main class="sb__canvas">
            @if (slide(); as s) {
              <label class="sb__title-field">
                <span class="sb__label">Slide title</span>
                <input
                  type="text"
                  spellcheck="true"
                  lang="en"
                  maxlength="200"
                  placeholder="What is this slide about?"
                  [ngModel]="s.title"
                  (ngModelChange)="patchSlide({ title: $event })"
                  data-testid="slide-title"
                />
              </label>
              <assurance-slide-view
                [slide]="s"
                [pictures]="pictureUrls()"
                [clip]="clipUrls().get(s.id) ?? null"
                [editable]="true"
                [selectedBlockId]="blockId()"
                [questionLabel]="questionLabel"
                [gameLabel]="gameLabel"
                (blockSelected)="selectBlock($event)"
              />
              <div class="sb__slide-actions">
                <button type="button" (click)="onMoveSlide(-1)" [disabled]="slideIndex() === 0">
                  ↑ Move up
                </button>
                <button
                  type="button"
                  (click)="onMoveSlide(1)"
                  [disabled]="slideIndex() === deck().slides.length - 1"
                >
                  ↓ Move down
                </button>
                <button
                  type="button"
                  (click)="onDuplicate()"
                  [disabled]="deck().slides.length >= maxSlides"
                >
                  ⧉ Duplicate
                </button>
                <button type="button" (click)="patchSlide({ hidden: !s.hidden || undefined })">
                  {{ s.hidden ? '👁 Show to learners' : '🙈 Hide from learners' }}
                </button>
                <button type="button" class="sb__danger" (click)="onDeleteSlide()">
                  🗑 Delete slide
                </button>
              </div>
            } @else {
              <div class="sb__empty">
                <p class="sb__big">Let's build your first slide.</p>
                <button type="button" class="sb__publish" (click)="onAddSlide()">
                  ＋ Add a slide
                </button>
              </div>
            }
          </main>

          <!-- 3. What to do next -->
          <aside class="sb__panel" aria-label="Slide tools">
            @if (slide()) {
              <div class="sb__tabs" role="tablist">
                <button
                  type="button"
                  role="tab"
                  [attr.aria-selected]="panel() === 'add' || panel() === 'block'"
                  (click)="showAdd()"
                >
                  ＋ Add
                </button>
                <button
                  type="button"
                  role="tab"
                  [attr.aria-selected]="panel() === 'design'"
                  (click)="panel.set('design')"
                >
                  🎨 Look
                </button>
                <button
                  type="button"
                  role="tab"
                  [attr.aria-selected]="panel() === 'voice'"
                  (click)="panel.set('voice')"
                >
                  🎙 Voice
                </button>
              </div>
            }

            @switch (panel()) {
              @case ('add') {
                @if (slide(); as s) {
                  <h2 class="sb__h">Add to this slide</h2>
                  <div class="sb__tiles">
                    @for (t of tiles; track t.type) {
                      <button
                        type="button"
                        class="sb__tile"
                        [attr.data-testid]="'tile-' + t.type"
                        (click)="onAddBlock(t.type)"
                        [disabled]="s.blocks.length >= maxBlocks"
                      >
                        <span class="sb__tile-icon" aria-hidden="true">{{ t.icon }}</span>
                        <span class="sb__tile-label">{{ t.label }}</span>
                        <span class="sb__tile-hint">{{ t.hint }}</span>
                      </button>
                    }
                  </div>
                  <h2 class="sb__h">Video from your computer</h2>
                  <label class="sb__file">
                    <input
                      type="file"
                      accept="video/mp4,video/webm,video/quicktime"
                      data-testid="clip-file"
                      [disabled]="clipBusy()"
                      (change)="onClip($event)"
                    />
                    🎬 {{ clipUrls().has(s.id) ? 'Choose a different video' : 'Upload a video' }}
                  </label>
                  @if (clipBusy()) {
                    <p class="sb__hint" role="status">Uploading your video…</p>
                  } @else if (clipUrls().has(s.id)) {
                    <button
                      type="button"
                      class="sb__link"
                      data-testid="clip-remove"
                      (click)="onRemoveClip()"
                    >
                      Remove this video
                    </button>
                  }
                  <p class="sb__hint">
                    MP4 works best, up to {{ maxClipMb }} MB. It plays in place of the slide's
                    picture, and learners see it as soon as it's uploaded.
                  </p>
                  <p class="sb__hint">Tip: click anything on the slide to change it.</p>
                }
              }

              @case ('block') {
                @if (block(); as b) {
                  <h2 class="sb__h">{{ tileFor(b.type).icon }} {{ tileFor(b.type).label }}</h2>
                  @switch (b.type) {
                    @case ('text') {
                      <textarea
                        rows="6"
                        spellcheck="true"
                        lang="en"
                        aria-label="Text"
                        placeholder="Type your text"
                        [ngModel]="b.text"
                        (ngModelChange)="patchBlock({ text: $event })"
                      ></textarea>
                    }
                    @case ('bullets') {
                      <label class="sb__label" for="sb-bullets">One point per line</label>
                      <textarea
                        id="sb-bullets"
                        rows="6"
                        spellcheck="true"
                        lang="en"
                        [ngModel]="b.items.join('\\n')"
                        (ngModelChange)="patchBlock({ items: $event.split('\\n') })"
                      ></textarea>
                    }
                    @case ('picture') {
                      <label class="sb__file">
                        <input
                          type="file"
                          accept="image/jpeg,image/png,image/webp,image/gif"
                          (change)="onPicture($event, 'block')"
                        />
                        {{ b.assetRef ? 'Choose a different picture' : 'Choose a picture' }}
                      </label>
                      @if (uploading()) {
                        <p class="sb__hint">Making it smaller and saving it…</p>
                      }
                      <label class="sb__label" for="sb-alt"
                        >Describe the picture (for people who can't see it)</label
                      >
                      <input
                        id="sb-alt"
                        type="text"
                        spellcheck="true"
                        lang="en"
                        placeholder="e.g. A worker locking a breaker panel"
                        [ngModel]="b.alt"
                        (ngModelChange)="patchBlock({ alt: $event })"
                      />
                    }
                    @case ('video') {
                      <label class="sb__label" for="sb-video">Vimeo link</label>
                      <input
                        id="sb-video"
                        type="url"
                        placeholder="https://vimeo.com/123456789"
                        [ngModel]="b.url"
                        (ngModelChange)="patchBlock({ url: $event.trim() })"
                      />
                      @if (b.url && !vimeo(b.url)) {
                        <p class="sb__warn">
                          That doesn't look like a Vimeo link. Copy it from the video's Share
                          button.
                        </p>
                      }
                      <label class="sb__check">
                        <input
                          type="checkbox"
                          [ngModel]="b.mustFinish ?? false"
                          (ngModelChange)="patchBlock({ mustFinish: $event || undefined })"
                        />
                        Learners must watch to the end
                      </label>
                    }
                    @case ('callout') {
                      <div class="sb__choices" role="radiogroup" aria-label="Kind">
                        @for (t of tones; track t.value) {
                          <button
                            type="button"
                            role="radio"
                            [attr.aria-checked]="b.tone === t.value"
                            (click)="patchBlock({ tone: t.value })"
                          >
                            {{ t.label }}
                          </button>
                        }
                      </div>
                      <textarea
                        rows="4"
                        spellcheck="true"
                        lang="en"
                        aria-label="Message"
                        [ngModel]="b.text"
                        (ngModelChange)="patchBlock({ text: $event })"
                      ></textarea>
                    }
                    @case ('check') {
                      @if (questions().length) {
                        <label class="sb__label" for="sb-q">Which question?</label>
                        <select
                          id="sb-q"
                          [ngModel]="b.questionId"
                          (ngModelChange)="patchBlock({ questionId: $event })"
                        >
                          <option value="">Choose a question</option>
                          @for (q of questions(); track q.id) {
                            <option [value]="q.id">{{ q.prompt }}</option>
                          }
                        </select>
                      } @else {
                        <p class="sb__warn">
                          This lesson has no questions yet. Make a quiz on the
                          <a routerLink="/quizzes">Quizzes</a> page, then pick it for this lesson on
                          the course page.
                        </p>
                      }
                    }
                    @case ('game') {
                      @if (games().length) {
                        <label class="sb__label" for="sb-g">Which game?</label>
                        <select
                          id="sb-g"
                          [ngModel]="b.gameId"
                          (ngModelChange)="patchBlock({ gameId: $event })"
                        >
                          <option value="">Choose a game</option>
                          @for (g of games(); track g.id) {
                            <option [value]="g.id">{{ g.title }}</option>
                          }
                        </select>
                      } @else {
                        <p class="sb__warn">
                          You have no games yet. Make one on the
                          <a routerLink="/games">Games</a> page.
                        </p>
                      }
                    }
                    @case ('question') {
                      <label class="sb__label" for="sb-qp">Your question</label>
                      <textarea
                        id="sb-qp"
                        rows="3"
                        spellcheck="true"
                        lang="en"
                        placeholder="For example: What do you do before you open the panel?"
                        [ngModel]="b.prompt"
                        (ngModelChange)="patchBlock({ prompt: $event })"
                      ></textarea>
                      <p class="sb__label" id="sb-answers">
                        Answers
                        <span class="sb__soft">
                          (tick {{ b.multiple ? 'every right one' : 'the right one' }})
                        </span>
                      </p>
                      <ul class="sb__answers" aria-labelledby="sb-answers">
                        @for (c of b.choices; track c.id; let i = $index) {
                          <li class="sb__answer">
                            <button
                              type="button"
                              class="sb__right"
                              [attr.role]="b.multiple ? 'checkbox' : 'radio'"
                              [attr.aria-checked]="(b.correct ?? []).includes(c.id)"
                              [attr.aria-label]="'Answer ' + (i + 1) + ' is right'"
                              [attr.data-testid]="'right-' + i"
                              (click)="onToggleCorrect(c.id)"
                            >
                              ✓
                            </button>
                            <input
                              type="text"
                              spellcheck="true"
                              lang="en"
                              [attr.aria-label]="'Answer ' + (i + 1)"
                              [attr.data-testid]="'answer-' + i"
                              [placeholder]="'Answer ' + (i + 1)"
                              [ngModel]="c.text"
                              (ngModelChange)="onChoiceText(c.id, $event)"
                            />
                            <button
                              type="button"
                              class="sb__x"
                              [attr.aria-label]="'Remove answer ' + (i + 1)"
                              [disabled]="b.choices.length <= 2"
                              (click)="onRemoveChoice(c.id)"
                            >
                              ✕
                            </button>
                          </li>
                        }
                      </ul>
                      <button
                        type="button"
                        data-testid="add-answer"
                        [disabled]="b.choices.length >= maxChoices"
                        (click)="onAddChoice()"
                      >
                        + Add an answer
                      </button>
                      <label class="sb__check">
                        <input
                          type="checkbox"
                          [ngModel]="!!b.multiple"
                          (ngModelChange)="onMultiple($event)"
                        />
                        More than one answer is right
                      </label>
                      <label class="sb__label" for="sb-qe">
                        Explain the answer <span class="sb__soft">(shown after they answer)</span>
                      </label>
                      <textarea
                        id="sb-qe"
                        rows="3"
                        spellcheck="true"
                        lang="en"
                        [ngModel]="b.explain ?? ''"
                        (ngModelChange)="patchBlock({ explain: $event || undefined })"
                      ></textarea>
                      <p class="sb__label" id="sb-xp">XP for a right first answer</p>
                      <div class="sb__choices" role="radiogroup" aria-labelledby="sb-xp">
                        @for (x of xpOptions; track x) {
                          <button
                            type="button"
                            role="radio"
                            [attr.aria-checked]="b.xp === x"
                            (click)="patchBlock({ xp: x })"
                          >
                            {{ x === 0 ? 'No XP' : x + ' XP' }}
                          </button>
                        }
                      </div>
                    }
                    @case ('acknowledge') {
                      <label class="sb__label" for="sb-ack">What the learner agrees to</label>
                      <input
                        id="sb-ack"
                        type="text"
                        spellcheck="true"
                        lang="en"
                        [ngModel]="b.text"
                        (ngModelChange)="patchBlock({ text: $event })"
                      />
                    }
                  }
                  <div class="sb__row">
                    <button type="button" (click)="onMoveBlock(-1)">↑ Up</button>
                    <button type="button" (click)="onMoveBlock(1)">↓ Down</button>
                    <button type="button" class="sb__danger" (click)="onRemoveBlock()">
                      🗑 Remove
                    </button>
                  </div>
                  <button type="button" class="sb__done" (click)="showAdd()">✓ Done</button>
                }
              }

              @case ('design') {
                @if (slide(); as s) {
                  <h2 class="sb__h">Layout</h2>
                  <select
                    aria-label="Layout"
                    [ngModel]="s.layout ?? 'content'"
                    (ngModelChange)="patchSlide({ layout: $event })"
                  >
                    @for (l of layouts; track l.value) {
                      <option [value]="l.value">{{ l.label }}</option>
                    }
                  </select>

                  <h2 class="sb__h">Transition</h2>
                  <p class="sb__hint">How this slide appears when the learner gets to it.</p>
                  <div
                    class="sb__choices"
                    role="radiogroup"
                    aria-label="Transition"
                    data-testid="transitions"
                  >
                    @for (t of transitions; track t.value) {
                      <button
                        type="button"
                        role="radio"
                        [attr.aria-checked]="(s.transition ?? 'none') === t.value"
                        (click)="onTransition(t.value, false)"
                      >
                        {{ t.label }}
                      </button>
                    }
                  </div>
                  <button
                    type="button"
                    class="sb__link"
                    (click)="onTransition(s.transition ?? 'none', true)"
                  >
                    Use this transition on every slide
                  </button>

                  <h2 class="sb__h">Background</h2>
                  <div
                    class="sb__swatches"
                    role="radiogroup"
                    aria-label="Background colour"
                    data-testid="swatches"
                  >
                    <button
                      type="button"
                      role="radio"
                      class="sb__swatch sb__swatch--none"
                      [attr.aria-checked]="!s.background"
                      (click)="onBackground(null)"
                      title="Default"
                    >
                      ⊘
                    </button>
                    @for (c of swatches; track c) {
                      <button
                        type="button"
                        role="radio"
                        class="sb__swatch"
                        [style.background]="c"
                        [attr.aria-checked]="bgColor() === c"
                        [attr.aria-label]="'Colour ' + c"
                        (click)="onBackground({ kind: 'color', color: c })"
                      ></button>
                    }
                    <label class="sb__swatch sb__swatch--custom" title="Pick any colour">
                      🎨
                      <input
                        type="color"
                        aria-label="Pick any colour"
                        [ngModel]="bgColor() ?? '#ffffff'"
                        (ngModelChange)="
                          onBackground({ kind: 'color', color: $event.toUpperCase() })
                        "
                      />
                    </label>
                  </div>
                  <label class="sb__file">
                    <input
                      type="file"
                      accept="image/jpeg,image/png,image/webp"
                      (change)="onPicture($event, 'background')"
                    />
                    🖼️ Use a picture as the background
                  </label>
                  @if (s.background?.kind === 'picture') {
                    <label class="sb__check">
                      <input type="checkbox" [ngModel]="bgDim()" (ngModelChange)="onDim($event)" />
                      Darken the picture so text is easy to read
                    </label>
                  }
                }
              }

              @case ('voice') {
                @if (slide(); as s) {
                  <h2 class="sb__h">What the voice says</h2>
                  <textarea
                    rows="7"
                    spellcheck="true"
                    lang="en"
                    aria-label="Narration script"
                    placeholder="Type what the narrator should say on this slide."
                    [ngModel]="s.narration?.script ?? ''"
                    (ngModelChange)="onScript($event)"
                    data-testid="script"
                  ></textarea>
                  <h2 class="sb__h">Voice</h2>
                  <select
                    aria-label="Voice"
                    [ngModel]="s.narration?.voice || defaultVoice()"
                    (ngModelChange)="onVoice($event)"
                    data-testid="voice"
                  >
                    @for (group of voiceGroups(); track group.language) {
                      <optgroup [label]="group.language">
                        @for (v of group.voices; track v.id) {
                          <option [value]="v.id">
                            {{ v.name }}, {{ v.gender === 'female' ? 'woman' : 'man' }} ·
                            {{ v.style }}
                          </option>
                        }
                      </optgroup>
                    }
                  </select>
                  <button type="button" class="sb__link" (click)="onVoiceForAll()">
                    Use this voice on every slide
                  </button>
                  <p class="sb__hint">The voice is recorded when you publish.</p>
                }
              }

              @case ('publish') {
                <h2 class="sb__h">Ready to publish?</h2>
                @if (stats(); as st) {
                  <p class="sb__hint">
                    {{ st.visibleSlides }} slides · about {{ st.estimatedMinutes }} min ·
                    {{ st.questions }} questions
                  </p>
                }
                @if (blockers().length) {
                  <p class="sb__warn">Fix these first:</p>
                } @else {
                  <p class="sb__ok">✓ Nothing is stopping you.</p>
                }
                <ul class="sb__issues" data-testid="issues">
                  @for (i of issues(); track $index) {
                    <li [class]="'sb__issue sb__issue--' + i.severity">
                      <span>{{ i.severity === 'blocker' ? '⛔' : '⚠️' }} {{ i.message }}</span>
                      @if (i.slideId) {
                        <button type="button" (click)="goTo(i)">Fix</button>
                      }
                    </li>
                  }
                </ul>
                <button
                  type="button"
                  class="sb__publish sb__publish--wide"
                  data-testid="publish"
                  [disabled]="blockers().length > 0 || publishing() || saveState() !== 'saved'"
                  (click)="onPublish()"
                >
                  {{ publishing() ? 'Publishing…' : 'Publish to my learners' }}
                </button>
                @if (saveState() !== 'saved') {
                  <p class="sb__hint">Waiting for your last change to save…</p>
                }
                @if (publishedVersion()) {
                  <p class="sb__ok">Learners see version {{ publishedVersion() }}.</p>
                }
                <button type="button" class="sb__link" (click)="showAdd()">
                  ← Back to editing
                </button>
              }
            }
          </aside>
        </div>
      }

      @if (previewing()) {
        <div class="sb__preview" role="dialog" aria-modal="true" aria-label="Preview">
          <div class="sb__preview-box">
            <div class="sb__row sb__row--end">
              <span class="sb__hint">This is what learners will see.</span>
              <button type="button" (click)="previewing.set(false)">✕ Close preview</button>
            </div>
            <assurance-slide-deck-player
              [deck]="deck()"
              [pictures]="pictureUrls()"
              [clips]="clipUrls()"
              [startAt]="visibleIndex()"
              [questionLabel]="questionLabel"
              [gameLabel]="gameLabel"
              finishLabel="Close preview"
              (finished)="previewing.set(false)"
            />
          </div>
        </div>
      }
    </section>
  `,
  styles: [
    `
      .sb {
        display: flex;
        flex-direction: column;
        gap: 12px;
        font-size: 1rem;
      }
      .sb__top {
        display: flex;
        align-items: center;
        gap: 10px;
        flex-wrap: wrap;
      }
      .sb__lesson {
        font-size: 1.25rem;
        margin: 0 auto 0 8px;
      }
      .sb__save {
        font-size: 0.9rem;
        color: #64748b;
      }
      .sb__save--error,
      .sb__save--conflict {
        color: #b91c1c;
        font-weight: 600;
      }
      .sb__tool,
      .sb__body button {
        font: inherit;
        min-height: 40px;
        padding: 6px 14px;
        border-radius: 8px;
        border: 1px solid #cbd5e1;
        background: #fff;
        cursor: pointer;
      }
      .sb__tool:disabled,
      .sb__body button:disabled {
        opacity: 0.45;
        cursor: default;
      }
      .sb__publish {
        font: inherit;
        font-weight: 700;
        min-height: 44px;
        padding: 8px 20px;
        border-radius: 999px;
        border: 0;
        background: #16a34a;
        color: #fff;
        cursor: pointer;
      }
      .sb__publish:disabled {
        background: #94a3b8;
        cursor: default;
      }
      .sb__publish--wide {
        width: 100%;
        margin-top: 12px;
      }
      .sb__badge {
        display: inline-block;
        margin-left: 6px;
        min-width: 22px;
        border-radius: 11px;
        background: #fff;
        color: #b91c1c;
        font-size: 0.8rem;
      }
      .sb__error {
        background: #fee2e2;
        color: #7f1d1d;
        padding: 10px 14px;
        border-radius: 8px;
      }
      .sb__body {
        display: grid;
        grid-template-columns: 220px minmax(0, 1fr) 320px;
        gap: 16px;
        align-items: start;
      }
      .sb__rail ol {
        list-style: none;
        margin: 0 0 8px;
        padding: 0;
        display: flex;
        flex-direction: column;
        gap: 6px;
        max-height: 70vh;
        overflow: auto;
      }
      .sb__thumb {
        width: 100%;
        display: flex;
        gap: 8px;
        align-items: center;
        text-align: left;
      }
      .sb__thumb--on {
        border-color: #2563eb !important;
        box-shadow: 0 0 0 2px #2563eb inset;
      }
      .sb__thumb--hidden {
        opacity: 0.5;
      }
      .sb__num {
        font-weight: 700;
        color: #64748b;
        min-width: 1.5em;
      }
      .sb__thumb-title {
        flex: 1;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
      .sb__dot {
        background: #fee2e2;
        color: #b91c1c;
        border-radius: 10px;
        padding: 0 7px;
        font-size: 0.8rem;
      }
      .sb__add-slide {
        width: 100%;
        font-weight: 600;
      }
      .sb__canvas {
        display: flex;
        flex-direction: column;
        gap: 10px;
      }
      .sb__title-field {
        display: flex;
        flex-direction: column;
        gap: 4px;
      }
      .sb__title-field input {
        font-size: 1.2rem;
        padding: 8px 10px;
      }
      .sb__slide-actions,
      .sb__row {
        display: flex;
        gap: 8px;
        flex-wrap: wrap;
      }
      .sb__row--end {
        justify-content: space-between;
        align-items: center;
        margin-bottom: 8px;
      }
      .sb__danger {
        color: #b91c1c;
      }
      .sb__empty {
        text-align: center;
        padding: 64px 0;
      }
      .sb__big {
        font-size: 1.4rem;
      }
      .sb__panel {
        display: flex;
        flex-direction: column;
        gap: 10px;
      }
      .sb__panel textarea,
      .sb__panel input[type='text'],
      .sb__panel input[type='url'],
      .sb__panel select {
        width: 100%;
        box-sizing: border-box;
        font: inherit;
        padding: 8px 10px;
        border-radius: 8px;
        border: 1px solid #cbd5e1;
      }
      .sb__tabs {
        display: flex;
        gap: 6px;
      }
      .sb__tabs button {
        flex: 1;
      }
      .sb__tabs [aria-selected='true'] {
        background: #eff6ff;
        border-color: #2563eb;
        font-weight: 600;
      }
      .sb__h {
        font-size: 1.05rem;
        margin: 8px 0 0;
      }
      .sb__tiles {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 8px;
      }
      .sb__tile {
        display: flex !important;
        flex-direction: column;
        align-items: flex-start;
        gap: 2px;
        text-align: left;
        padding: 10px !important;
        min-height: 84px !important;
      }
      .sb__tile-icon {
        font-size: 1.5rem;
      }
      .sb__tile-label {
        font-weight: 700;
      }
      .sb__tile-hint {
        font-size: 0.8rem;
        color: #64748b;
      }
      .sb__hint {
        color: #64748b;
        font-size: 0.9rem;
        margin: 0;
      }
      .sb__warn {
        color: #92400e;
        background: #fef3c7;
        padding: 8px 10px;
        border-radius: 8px;
        margin: 0;
      }
      .sb__ok {
        color: #166534;
        margin: 0;
      }
      .sb__label {
        font-weight: 600;
        font-size: 0.9rem;
      }
      .sb__check {
        display: flex;
        gap: 8px;
        align-items: center;
      }
      .sb__soft {
        font-weight: 400;
        color: #64748b;
      }
      .sb__answers {
        list-style: none;
        margin: 0;
        padding: 0;
        display: grid;
        gap: 6px;
      }
      .sb__answer {
        display: flex;
        gap: 6px;
        align-items: center;
      }
      .sb__answer input {
        flex: 1;
        min-width: 0;
      }
      .sb__right,
      .sb__x {
        flex: none;
        width: 36px;
        height: 36px;
        padding: 0;
        border-radius: 8px;
      }
      .sb__right {
        color: transparent;
        border: 2px solid #94a3b8;
        background: #fff;
        font-weight: 800;
      }
      .sb__right[aria-checked='true'] {
        color: #fff;
        background: #16a34a;
        border-color: #16a34a;
      }
      .sb__choices {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
      }
      .sb__choices [aria-checked='true'] {
        background: #2563eb;
        color: #fff;
        border-color: #2563eb;
      }
      .sb__swatches {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
      }
      .sb__swatch {
        width: 40px !important;
        height: 40px;
        min-height: 40px !important;
        padding: 0 !important;
        border-radius: 50% !important;
        border: 2px solid #cbd5e1 !important;
        position: relative;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        cursor: pointer;
      }
      .sb__swatch[aria-checked='true'] {
        box-shadow: 0 0 0 3px #2563eb;
      }
      .sb__swatch--custom input {
        position: absolute;
        inset: 0;
        opacity: 0;
        cursor: pointer;
      }
      .sb__file {
        display: block;
        border: 2px dashed #94a3b8;
        border-radius: 8px;
        padding: 12px;
        text-align: center;
        cursor: pointer;
        font-weight: 600;
      }
      .sb__file input {
        display: none;
      }
      .sb__link {
        border: 0 !important;
        background: none !important;
        color: #2563eb;
        text-decoration: underline;
        padding: 0 !important;
        min-height: 0 !important;
        text-align: left;
      }
      .sb__done {
        background: #2563eb !important;
        color: #fff;
        border-color: #2563eb !important;
        font-weight: 600;
      }
      .sb__issues {
        list-style: none;
        padding: 0;
        margin: 0;
        display: flex;
        flex-direction: column;
        gap: 6px;
      }
      .sb__issue {
        display: flex;
        justify-content: space-between;
        gap: 8px;
        align-items: center;
        padding: 8px;
        border-radius: 8px;
      }
      .sb__issue--blocker {
        background: #fee2e2;
      }
      .sb__issue--warning {
        background: #fef9c3;
      }
      .sb__preview {
        position: fixed;
        inset: 0;
        background: rgb(15 23 42 / 0.75);
        display: flex;
        align-items: center;
        justify-content: center;
        z-index: 1000;
        padding: 24px;
      }
      .sb__preview-box {
        background: #fff;
        border-radius: 16px;
        padding: 16px;
        width: min(1100px, 100%);
      }
      @media (max-width: 1100px) {
        .sb__body {
          grid-template-columns: 1fr;
        }
      }
    `,
  ],
})
export class SlideBuilderComponent implements OnInit {
  /** Route params: the course (`:id`) and the lesson (`:lessonId`). */
  readonly id = input.required<string>();
  readonly lessonId = input.required<string>();

  private readonly builder = inject(BuilderApi);
  private readonly authoring = inject(AuthoringApi);

  protected readonly tiles = TILES;
  protected readonly transitions = TRANSITIONS;
  protected readonly layouts = LAYOUTS;
  protected readonly swatches = SWATCHES;
  protected readonly maxSlides = MAX_SLIDES;
  protected readonly maxBlocks = MAX_BLOCKS_PER_SLIDE;
  protected readonly tones: { value: Tone; label: string }[] = [
    { value: 'hazard', label: '⚠️ Warning' },
    { value: 'rule', label: '⛔ Rule' },
    { value: 'tip', label: '💡 Tip' },
  ];

  protected readonly lesson = signal<ApiLesson | null>(null);
  protected readonly games = signal<ApiGame[]>([]);
  protected readonly voices = signal<NarrationVoice[]>([]);
  protected readonly loaded = signal(false);
  protected readonly loadError = signal<string | null>(null);

  protected readonly deck = signal<Deck>(emptyDeck());
  private readonly revision = signal(0);
  protected readonly issues = signal<DeckIssue[]>([]);
  protected readonly stats = signal<DeckStats | null>(null);
  protected readonly publishedVersion = signal<number | null>(null);

  protected readonly slideId = signal<string | null>(null);
  protected readonly blockId = signal<string | null>(null);
  protected readonly panel = signal<Panel>('add');
  protected readonly previewing = signal(false);
  protected readonly uploading = signal(false);
  protected readonly publishing = signal(false);
  protected readonly pictureUrls = signal<ReadonlyMap<string, string>>(new Map());
  /** Slide id to a playable URL of the video uploaded for it. */
  protected readonly clipUrls = signal<ReadonlyMap<string, string>>(new Map());
  protected readonly clipBusy = signal(false);
  protected readonly maxClipMb = MAX_CLIP_MB;

  protected readonly saveState = signal<SaveState>('saved');
  protected readonly saveError = signal<string | null>(null);
  private readonly past = signal<Deck[]>([]);
  private readonly future = signal<Deck[]>([]);
  private saveTimer: ReturnType<typeof setTimeout> | null = null;
  private inFlight = false;
  /** Bumped on every local edit, so a save response can tell if it is still current. */
  private editCount = 0;

  constructor() {
    inject(DestroyRef).onDestroy(() => {
      if (this.saveTimer) clearTimeout(this.saveTimer);
      if (this.saveState() === 'unsaved') void this.save();
    });
  }

  protected readonly slide = computed(
    () => this.deck().slides.find((s) => s.id === this.slideId()) ?? null,
  );
  protected readonly slideIndex = computed(() =>
    this.deck().slides.findIndex((s) => s.id === this.slideId()),
  );
  protected readonly visibleIndex = computed(() =>
    Math.max(
      0,
      this.deck()
        .slides.filter((s) => !s.hidden)
        .findIndex((s) => s.id === this.slideId()),
    ),
  );
  protected readonly block = computed(
    () => this.slide()?.blocks.find((b) => b.id === this.blockId()) ?? null,
  );
  protected readonly blockers = computed(() =>
    this.issues().filter((i) => i.severity === 'blocker'),
  );
  protected readonly canUndo = computed(() => this.past().length > 0);
  protected readonly canRedo = computed(() => this.future().length > 0);
  protected readonly questions = computed(() => this.lesson()?.quiz?.questions ?? []);
  protected readonly defaultVoice = computed(() => this.voices()[0]?.id ?? 'af_heart');
  protected readonly voiceGroups = computed(() => {
    const groups: { language: string; voices: NarrationVoice[] }[] = [];
    for (const v of this.voices()) {
      let g = groups.find((x) => x.language === v.language);
      if (!g) groups.push((g = { language: v.language, voices: [] }));
      g.voices.push(v);
    }
    return groups;
  });
  protected readonly bgColor = computed(() => {
    const bg = this.slide()?.background;
    return bg?.kind === 'color' ? bg.color : null;
  });
  protected readonly bgDim = computed(() => {
    const bg = this.slide()?.background;
    return bg?.kind === 'picture' ? bg.dim !== false : true;
  });
  protected readonly saveLabel = computed(
    () =>
      ({
        saved: this.revision() ? '✓ All changes saved' : '',
        unsaved: 'Saving soon…',
        saving: 'Saving…',
        error: "Couldn't save. Retrying when you make a change.",
        conflict: 'Not saved',
      })[this.saveState()],
  );

  protected readonly questionLabel = (id: string): string => {
    if (!id) return 'Pick a question';
    return this.questions().find((q) => q.id === id)?.prompt ?? 'This question was deleted';
  };
  protected readonly gameLabel = (id: string): string => {
    if (!id) return 'Pick a game';
    return this.games().find((g) => g.id === id)?.title ?? 'This game was deleted';
  };

  async ngOnInit(): Promise<void> {
    try {
      const [lesson, draft, games, voices] = await Promise.all([
        this.authoring.lesson(this.lessonId()),
        this.builder.draft(this.lessonId()),
        this.authoring.games().catch(() => [] as ApiGame[]),
        this.builder.voices().catch(() => [] as NarrationVoice[]),
      ]);
      this.lesson.set(lesson);
      this.games.set(games);
      this.voices.set(voices);
      this.applyServer(
        draft.deck,
        draft.revision,
        draft.issues,
        draft.stats,
        draft.publishedVersion,
      );
      this.slideId.set(draft.deck.slides[0]?.id ?? null);
      this.loaded.set(true);
      void this.loadPictures();
      void this.loadClips();
    } catch (err) {
      this.loadError.set(authoringErrorMessage(err, 'Could not open this lesson.'));
    }
  }

  protected async reload(): Promise<void> {
    const draft = await this.builder.draft(this.lessonId());
    this.past.set([]);
    this.future.set([]);
    this.applyServer(draft.deck, draft.revision, draft.issues, draft.stats, draft.publishedVersion);
    if (!this.slide()) this.slideId.set(draft.deck.slides[0]?.id ?? null);
    this.saveState.set('saved');
  }

  private applyServer(
    deck: Deck,
    revision: number,
    issues: DeckIssue[],
    stats: DeckStats,
    published: number | null,
  ): void {
    this.deck.set(deck);
    this.revision.set(revision);
    this.issues.set(issues);
    this.stats.set(stats);
    this.publishedVersion.set(published);
  }

  // --- editing -------------------------------------------------------------

  /** Every change goes through here: it is undoable and saved shortly after. */
  private change(next: Deck): void {
    if (next === this.deck()) return;
    this.past.update((p) => [...p.slice(-HISTORY_LIMIT + 1), this.deck()]);
    this.future.set([]);
    this.deck.set(next);
    this.editCount++;
    this.scheduleSave();
  }

  protected undo(): void {
    const past = this.past();
    if (!past.length) return;
    this.future.update((f) => [this.deck(), ...f]);
    this.past.set(past.slice(0, -1));
    this.deck.set(past[past.length - 1]);
    this.afterHistoryMove();
  }

  protected redo(): void {
    const [next, ...rest] = this.future();
    if (!next) return;
    this.past.update((p) => [...p, this.deck()]);
    this.future.set(rest);
    this.deck.set(next);
    this.afterHistoryMove();
  }

  private afterHistoryMove(): void {
    if (!this.slide()) this.slideId.set(this.deck().slides[0]?.id ?? null);
    if (!this.block()) this.showAdd();
    this.editCount++;
    this.scheduleSave();
  }

  protected selectSlide(id: string): void {
    this.slideId.set(id);
    this.showAdd();
  }

  protected selectBlock(id: string): void {
    this.blockId.set(id);
    this.panel.set('block');
  }

  protected showAdd(): void {
    this.blockId.set(null);
    this.panel.set('add');
  }

  protected tileFor(type: BlockType): Tile {
    return TILES.find((t) => t.type === type) ?? TILES[0];
  }

  protected vimeo(url: string): boolean {
    return isVimeoUrl(url);
  }

  protected onAddSlide(): void {
    const slide = newSlide();
    this.change(addSlide(this.deck(), this.slideId() ?? undefined, slide));
    this.selectSlide(slide.id);
  }

  protected onDuplicate(): void {
    const id = this.slideId();
    const result = id ? duplicateSlide(this.deck(), id) : null;
    if (!result) return;
    this.change(result.deck);
    this.selectSlide(result.copy.id);
  }

  protected onDeleteSlide(): void {
    const id = this.slideId();
    if (!id) return;
    const at = this.slideIndex();
    const next = removeSlide(this.deck(), id);
    this.change(next);
    this.slideId.set(next.slides[Math.min(at, next.slides.length - 1)]?.id ?? null);
    this.showAdd();
  }

  protected onMoveSlide(by: -1 | 1): void {
    const id = this.slideId();
    if (id) this.change(moveSlide(this.deck(), id, by));
  }

  protected patchSlide(patch: Partial<Omit<Slide, 'id'>>): void {
    const id = this.slideId();
    if (id) this.change(updateSlide(this.deck(), id, patch));
  }

  protected onAddBlock(type: BlockType): void {
    const id = this.slideId();
    if (!id) return;
    const block = newBlock(type);
    this.change(addBlock(this.deck(), id, block));
    this.selectBlock(block.id);
  }

  protected readonly maxChoices = MAX_CHOICES;
  protected readonly xpOptions = [0, 5, 10, 20, 50];

  private patchQuestion(fn: (q: QuestionBlock) => QuestionBlock): void {
    const slideId = this.slideId();
    const block = this.block();
    if (slideId && block?.type === 'question')
      this.change(updateBlock(this.deck(), slideId, fn(block)));
  }

  protected onAddChoice(): void {
    this.patchQuestion(addChoice);
  }

  protected onRemoveChoice(choiceId: string): void {
    this.patchQuestion((q) => removeChoice(q, choiceId));
  }

  protected onChoiceText(choiceId: string, text: string): void {
    this.patchQuestion((q) => setChoiceText(q, choiceId, text));
  }

  protected onToggleCorrect(choiceId: string): void {
    this.patchQuestion((q) => toggleCorrect(q, choiceId));
  }

  protected onMultiple(on: boolean): void {
    this.patchQuestion((q) => setMultiple(q, on));
  }

  protected patchBlock(patch: Record<string, unknown>): void {
    const slideId = this.slideId();
    const block = this.block();
    if (slideId && block)
      this.change(updateBlock(this.deck(), slideId, { ...block, ...patch } as Block));
  }

  protected onMoveBlock(by: -1 | 1): void {
    const slideId = this.slideId();
    const blockId = this.blockId();
    if (slideId && blockId) this.change(moveBlock(this.deck(), slideId, blockId, by));
  }

  protected onRemoveBlock(): void {
    const slideId = this.slideId();
    const blockId = this.blockId();
    if (!slideId || !blockId) return;
    this.change(removeBlock(this.deck(), slideId, blockId));
    this.showAdd();
  }

  protected onTransition(value: Transition, everySlide: boolean): void {
    const id = this.slideId();
    if (id) this.change(setTransition(this.deck(), everySlide ? 'all' : id, value));
  }

  protected onBackground(bg: Background | null): void {
    const id = this.slideId();
    if (id) this.change(setBackground(this.deck(), id, bg));
  }

  protected onDim(dim: boolean): void {
    const bg = this.slide()?.background;
    if (bg?.kind === 'picture') this.onBackground({ ...bg, dim });
  }

  protected onScript(script: string): void {
    const s = this.slide();
    if (!s) return;
    const voice = s.narration?.voice || this.defaultVoice();
    this.patchSlide({ narration: script ? { script, voice } : undefined });
  }

  protected onVoice(voice: string): void {
    const s = this.slide();
    if (s) this.patchSlide({ narration: { script: s.narration?.script ?? '', voice } });
  }

  protected onVoiceForAll(): void {
    const voice = this.slide()?.narration?.voice || this.defaultVoice();
    const deck = this.deck();
    this.change({
      ...deck,
      slides: deck.slides.map((s) =>
        s.narration ? { ...s, narration: { ...s.narration, voice } } : s,
      ),
    });
  }

  protected async onPicture(event: Event, target: 'block' | 'background'): Promise<void> {
    const inputEl = event.target as HTMLInputElement;
    const file = inputEl.files?.[0];
    inputEl.value = '';
    if (!file) return;
    this.uploading.set(true);
    this.saveError.set(null);
    try {
      const { blob, fileName } = await shrinkPicture(file);
      const asset = await this.authoring.uploadAsset(blob, fileName);
      this.pictureUrls.update((m) => new Map(m).set(asset.assetRef, URL.createObjectURL(blob)));
      if (target === 'block') this.patchBlock({ assetRef: asset.assetRef });
      else this.onBackground({ kind: 'picture', assetRef: asset.assetRef, dim: true });
    } catch (err) {
      this.saveError.set(
        err instanceof Error && !(err instanceof HttpErrorResponse)
          ? err.message
          : authoringErrorMessage(err, "Couldn't add that picture."),
      );
    } finally {
      this.uploading.set(false);
    }
  }

  /**
   * Upload a video for the open slide. The slide has to be saved first, because the
   * server only puts a video on a slide it knows.
   */
  protected async onClip(event: Event): Promise<void> {
    const inputEl = event.target as HTMLInputElement;
    const file = inputEl.files?.[0];
    inputEl.value = '';
    const slideId = this.slideId();
    if (!file || !slideId) return;
    if (!file.type.startsWith('video/')) {
      this.saveError.set("That file isn't a video. Choose an MP4.");
      return;
    }
    if (file.size > MAX_CLIP_MB * 1024 * 1024) {
      this.saveError.set(`That video is bigger than ${MAX_CLIP_MB} MB. Export a smaller one.`);
      return;
    }
    this.clipBusy.set(true);
    this.saveError.set(null);
    try {
      if (this.saveState() !== 'saved') {
        if (this.saveTimer) clearTimeout(this.saveTimer);
        await this.save();
      }
      const asset = await this.authoring.uploadAsset(file, file.name);
      await this.builder.setClip(this.lessonId(), slideId, asset.assetRef);
      this.clipUrls.update((m) => new Map(m).set(slideId, URL.createObjectURL(file)));
    } catch (err) {
      this.saveError.set(authoringErrorMessage(err, "Couldn't add that video."));
    } finally {
      this.clipBusy.set(false);
    }
  }

  protected async onRemoveClip(): Promise<void> {
    const slideId = this.slideId();
    if (!slideId) return;
    this.clipBusy.set(true);
    try {
      await this.builder.removeClip(this.lessonId(), slideId);
      this.clipUrls.update((m) => {
        const next = new Map(m);
        next.delete(slideId);
        return next;
      });
    } catch (err) {
      this.saveError.set(authoringErrorMessage(err, "Couldn't remove that video."));
    } finally {
      this.clipBusy.set(false);
    }
  }

  private async loadClips(): Promise<void> {
    try {
      const { clips } = await this.builder.clips(this.lessonId());
      const pairs = await Promise.all(
        Object.entries(clips).map(async ([slideId, ref]) => {
          try {
            const { url } = await this.authoring.assetUrl(ref.slice('asset:'.length));
            return [slideId, url] as const;
          } catch {
            return null;
          }
        }),
      );
      this.clipUrls.set(new Map(pairs.filter((p): p is readonly [string, string] => p !== null)));
    } catch {
      // The editor still works without the clips; they show again on the next load.
    }
  }

  /** Signed URLs for every picture in the deck, fetched once each. */
  private async loadPictures(): Promise<void> {
    const refs = new Set<string>();
    for (const s of this.deck().slides) {
      if (s.background?.kind === 'picture' && s.background.assetRef)
        refs.add(s.background.assetRef);
      for (const b of s.blocks) if (b.type === 'picture' && b.assetRef) refs.add(b.assetRef);
    }
    const missing = [...refs].filter((r) => !this.pictureUrls().has(r));
    const found = await Promise.all(
      missing.map(async (ref) => {
        try {
          return [ref, (await this.authoring.assetUrl(ref.slice('asset:'.length))).url] as const;
        } catch {
          return null;
        }
      }),
    );
    this.pictureUrls.update((m) => {
      const next = new Map(m);
      for (const pair of found) if (pair) next.set(pair[0], pair[1]);
      return next;
    });
  }

  protected issueCount(slideId: string): number {
    return this.issues().filter((i) => i.slideId === slideId && i.severity === 'blocker').length;
  }

  protected goTo(issue: DeckIssue): void {
    if (!issue.slideId) return;
    this.slideId.set(issue.slideId);
    if (issue.blockId) this.selectBlock(issue.blockId);
    else
      this.panel.set(
        issue.code === 'missing_voice'
          ? 'voice'
          : issue.code === 'background_missing'
            ? 'design'
            : 'add',
      );
  }

  // --- saving and publishing -----------------------------------------------

  private scheduleSave(): void {
    if (this.saveState() === 'conflict') return;
    this.saveState.set('unsaved');
    if (this.saveTimer) clearTimeout(this.saveTimer);
    this.saveTimer = setTimeout(() => void this.save(), SAVE_DELAY_MS);
  }

  /** Exposed for tests; normally called by the timer. */
  async save(): Promise<void> {
    if (this.inFlight) {
      this.scheduleSave();
      return;
    }
    this.saveTimer = null;
    this.inFlight = true;
    this.saveState.set('saving');
    const sentAt = this.editCount;
    try {
      const res = await this.builder.saveDraft(this.lessonId(), this.deck(), this.revision());
      this.revision.set(res.revision);
      this.issues.set(res.issues);
      this.stats.set(res.stats);
      this.publishedVersion.set(res.publishedVersion);
      this.saveError.set(null);
      this.saveState.set(this.editCount === sentAt ? 'saved' : 'unsaved');
      void this.loadPictures();
    } catch (err) {
      if (err instanceof HttpErrorResponse && err.status === 409) {
        this.saveState.set('conflict');
      } else {
        this.saveState.set('error');
        this.saveError.set(authoringErrorMessage(err, "Couldn't save your last change."));
      }
    } finally {
      this.inFlight = false;
      if (this.saveState() === 'unsaved' && !this.saveTimer) this.scheduleSave();
    }
  }

  protected async onPublish(): Promise<void> {
    this.publishing.set(true);
    this.saveError.set(null);
    try {
      const version = await this.builder.publish(this.lessonId(), this.revision());
      this.publishedVersion.set(version.number);
    } catch (err) {
      if (
        err instanceof HttpErrorResponse &&
        err.status === 400 &&
        Array.isArray(err.error?.issues)
      ) {
        this.issues.set(err.error.issues as DeckIssue[]);
      } else {
        this.saveError.set(authoringErrorMessage(err, "Couldn't publish. Try again."));
      }
    } finally {
      this.publishing.set(false);
    }
  }
}
