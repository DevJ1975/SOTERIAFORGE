import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import {
  BuilderApi,
  type BeatAnswer,
  type BeatAttempt,
  type BeatPlan,
  type ImmersiveLesson,
  type PublishedDeck,
  type SceneKit,
  type StageElement,
} from '@assurance/lms-core';
import { NgTemplateOutlet } from '@angular/common';
import { LESSON_RULES, type LessonRules } from './lesson-rules';
import { LessonOutline, type Spot } from './outline';

const WIDE = { x: 500, y: 500, zoom: 1000 };
/** A panorama shows a quarter turn (90 degrees) at zoom 1000. */
const QUARTER_TURN = 250;

function wrap(x: number): number {
  return ((x % 1000) + 1000) % 1000;
}

/**
 * A Forge Immersive lesson (format 2) on the web: the same scenes, beats and activities
 * as the iPhone and iPad app. The Rust core (WebAssembly) decides what each beat shows;
 * the server grades every activity and pays its XP on the first answer.
 *
 * Kit art isn't drawn yet: the stage shows the kit's anchors on a mood-lit backdrop,
 * like the apps.
 */
@Component({
  selector: 'assurance-immersive-lesson',
  standalone: true,
  imports: [NgTemplateOutlet],
  changeDetection: ChangeDetectionStrategy.OnPush,
  styles: `
    :host {
      display: block;
    }
    .imm {
      display: grid;
      gap: 12px;
    }
    .imm-top {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .imm-progress {
      flex: 1;
      height: 6px;
      border-radius: 3px;
      background: var(--sf-charcoal-3, #2a2d33);
      overflow: hidden;
    }
    .imm-progress > span {
      display: block;
      height: 100%;
      background: var(--sf-grad-ember, #dc481b);
      transition: width 300ms ease;
    }
    .stage {
      position: relative;
      width: 100%;
      overflow: hidden;
      border-radius: 12px;
      background: var(--sf-charcoal, #1f2125);
      user-select: none;
    }
    .stage.hunting {
      cursor: crosshair;
    }
    .scene {
      position: absolute;
      inset: 0;
      transform-origin: 50% 50%;
      transition: transform 1.2s ease-in-out;
    }
    .scene.cut {
      transition: none;
    }
    .scene.drift {
      transition-duration: 4s;
    }
    .backdrop {
      position: absolute;
      inset: 0;
    }
    .mood-normal {
      background: linear-gradient(var(--sf-charcoal-3, #2a2d33), var(--sf-charcoal, #1f2125));
    }
    .mood-dim {
      background: linear-gradient(var(--sf-charcoal-2, #25282d), #111316);
    }
    .mood-bright {
      background: linear-gradient(#737f8c, #40454d);
    }
    .mood-night {
      background: linear-gradient(#0a0f24, #02020a);
    }
    .pano {
      position: absolute;
      inset: 0;
      overflow: hidden;
      touch-action: pan-y;
    }
    .stage.panning {
      cursor: grab;
      touch-action: pan-y;
    }
    .horizon {
      position: absolute;
      left: 0;
      right: 0;
      height: 1px;
      background: rgba(255, 255, 255, 0.12);
    }
    .anchor {
      position: absolute;
      border: 1px dashed rgba(255, 255, 255, 0.18);
      border-radius: 6px;
    }
    .hunt-list ul {
      list-style: none;
      margin: 0.5rem 0 0;
      padding: 0;
      display: grid;
      gap: 0.35rem;
    }
    .hunt-list label {
      display: flex;
      gap: 0.5rem;
      align-items: center;
      cursor: pointer;
    }
    .anchor small {
      position: absolute;
      left: 4px;
      bottom: 2px;
      font-size: 10px;
      color: rgba(255, 255, 255, 0.3);
    }
    .el {
      position: absolute;
      transform: translate(-50%, -50%);
      color: #fff;
      font-size: 13px;
      font-weight: 600;
      animation: pop 300ms ease;
    }
    .el.em {
      filter: drop-shadow(0 0 8px rgba(255, 255, 255, 0.8));
    }
    .el.em.pulse {
      animation: pulse 1.6s ease-in-out infinite;
    }
    .hotspot {
      display: grid;
      justify-items: center;
      gap: 4px;
      background: none;
      border: 0;
      color: inherit;
      font: inherit;
      padding: 0;
      cursor: default;
    }
    .hotspot.can-open {
      cursor: pointer;
    }
    .hotspot i {
      width: 16px;
      height: 16px;
      border-radius: 50%;
      background: rgba(255, 255, 255, 0.9);
      box-shadow: 0 0 0 6px rgba(255, 255, 255, 0.25);
    }
    .hotspot.opened i {
      background: var(--sf-success, #2f9e5b);
    }
    .hotspot span,
    .label {
      padding: 3px 8px;
      border-radius: 999px;
      background: rgba(0, 0, 0, 0.55);
    }
    .label {
      background: rgba(255, 255, 255, 0.9);
      color: #000;
    }
    .callout {
      max-width: 180px;
      padding: 8px;
      border-radius: 8px;
      background: rgba(0, 0, 0, 0.7);
      border: 2px solid #d9d9d9;
      font-weight: 400;
    }
    .tone-hazard {
      border-color: var(--sf-ember, #dc481b);
    }
    .tone-tip {
      border-color: #40a6f2;
    }
    .tone-rule {
      border-color: var(--sf-amber, #f2a516);
    }
    .mark {
      position: absolute;
      width: 28px;
      height: 28px;
      transform: translate(-50%, -50%);
      border-radius: 50%;
      border: 3px solid var(--sf-amber, #f2a516);
      background: rgba(242, 165, 22, 0.25);
      pointer-events: none;
    }
    .overlay {
      position: absolute;
      inset: 0;
      pointer-events: none;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      padding: 12px;
    }
    .prompt {
      align-self: center;
      padding: 6px 14px;
      border-radius: 999px;
      background: rgba(0, 0, 0, 0.65);
      color: #fff;
      font-weight: 600;
    }
    .caption {
      align-self: center;
      max-width: 80%;
      padding: 8px 12px;
      border-radius: 10px;
      background: rgba(0, 0, 0, 0.6);
      color: #fff;
      text-align: center;
    }
    .panel {
      position: absolute;
      top: 12px;
      bottom: 12px;
      width: min(40%, 320px);
      overflow: auto;
      padding: 14px;
      border-radius: 14px;
      background: rgba(20, 22, 26, 0.85);
      color: #fff;
      backdrop-filter: blur(8px);
    }
    .panel.dock-leading {
      left: 12px;
    }
    .panel.dock-trailing {
      right: 12px;
    }
    .panel.dock-bottom {
      top: auto;
      left: 12px;
      right: 12px;
      width: auto;
      max-height: 40%;
    }
    .panel.dock-full {
      left: 12px;
      right: 12px;
      width: auto;
    }
    .panel h3 {
      margin: 0 0 6px;
      font-size: 18px;
    }
    .panel p,
    .panel li {
      margin: 0 0 6px;
      font-size: 14px;
    }
    .activity {
      display: grid;
      gap: 10px;
      padding: 14px;
      border-radius: 12px;
      border: 1px solid var(--sf-border, #e4e4e7);
    }
    .steps {
      display: grid;
      gap: 6px;
      margin: 0;
      padding: 0;
      list-style: none;
    }
    .steps li {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 8px 10px;
      border-radius: 8px;
      border: 1px solid var(--sf-border, #e4e4e7);
    }
    .steps li span {
      flex: 1;
    }
    .options {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }
    .result {
      padding: 10px 12px;
      border-radius: 8px;
      background: var(--sf-ember-soft, #fde8e0);
      color: var(--sf-ember-on-soft, #7a2508);
    }
    .result.pass {
      background: #e3f5ea;
      color: #145c32;
    }
    .nav {
      display: flex;
      justify-content: space-between;
      gap: 8px;
    }
    .sr-only {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip: rect(0 0 0 0);
      white-space: nowrap;
    }
    @keyframes pop {
      from {
        opacity: 0;
        transform: translate(-50%, -50%) scale(0.8);
      }
    }
    @keyframes pulse {
      50% {
        transform: translate(-50%, -50%) scale(1.08);
      }
    }
    @media (prefers-reduced-motion: reduce) {
      .scene,
      .el,
      .el.em.pulse {
        transition: none;
        animation: none;
      }
    }
  `,
  template: `
    @if (error(); as e) {
      <p class="sf-sub" role="alert">{{ e }}</p>
    }
    @if (plan(); as p) {
      <div class="imm">
        <div class="imm-top">
          <strong>{{ p.sceneTitle }}</strong>
          <div
            class="imm-progress"
            role="progressbar"
            [attr.aria-valuenow]="progress()"
            aria-valuemin="0"
            aria-valuemax="100"
          >
            <span [style.width.%]="progress()"></span>
          </div>
        </div>

        <div
          class="stage"
          [class.hunting]="hunting()"
          [style.aspect-ratio]="aspect()"
          [class.panning]="pano()"
          (click)="tapStage($event)"
          (pointerdown)="dragStart($event)"
          (pointermove)="dragMove($event)"
          (pointerup)="dragEnd()"
          (pointercancel)="dragEnd()"
          data-testid="stage"
        >
          @if (pano()) {
            <div class="pano" [class]="'pano mood-' + (p.stage.mood ?? 'normal')">
              <span class="horizon" [style.top.%]="horizon()"></span>
              @for (a of kit()?.anchors ?? []; track a.name) {
                @if (panoPoint(a.region.x + a.region.w / 2, a.region.y + a.region.h / 2); as at) {
                  <div
                    class="anchor"
                    [style.left.%]="at.x"
                    [style.top.%]="at.y"
                    [style.width.%]="(a.region.w * panoScale()) / 2.5"
                    [style.height.%]="(a.region.h / 10) * panoScale()"
                    style="transform: translate(-50%, -50%)"
                    aria-hidden="true"
                  ></div>
                }
              }
              @for (el of p.visible; track el.id) {
                @if (panoSpot(el); as at) {
                  <div
                    class="el"
                    [class.em]="p.emphasized.includes(el.id) && p.emphasis !== 'none'"
                    [class.pulse]="p.emphasis === 'pulse'"
                    [style.left.%]="at.x"
                    [style.top.%]="at.y"
                  >
                    <ng-container *ngTemplateOutlet="element; context: { $implicit: el }" />
                  </div>
                }
              }
              @for (t of taps(); track $index) {
                @if (panoPoint(t.x, t.y); as at) {
                  <span class="mark" [style.left.%]="at.x" [style.top.%]="at.y"></span>
                }
              }
            </div>
          } @else {
            <div
              class="scene"
              [class.cut]="p.move === 'cut'"
              [class.drift]="p.move === 'drift'"
              [style.transform]="framing()"
            >
              <div class="backdrop" [class]="'backdrop mood-' + (p.stage.mood ?? 'normal')"></div>
              @for (a of kit()?.anchors ?? []; track a.name) {
                <div
                  class="anchor"
                  [style.left.%]="a.region.x / 10"
                  [style.top.%]="a.region.y / 10"
                  [style.width.%]="a.region.w / 10"
                  [style.height.%]="a.region.h / 10"
                  aria-hidden="true"
                >
                  @if (a.description) {
                    <small>{{ a.description }}</small>
                  }
                </div>
              }
              @for (el of p.visible; track el.id) {
                @if (spot(el); as at) {
                  <div
                    class="el"
                    [class.em]="p.emphasized.includes(el.id) && p.emphasis !== 'none'"
                    [class.pulse]="p.emphasis === 'pulse'"
                    [style.left.%]="at.x"
                    [style.top.%]="at.y"
                  >
                    <ng-container *ngTemplateOutlet="element; context: { $implicit: el }" />
                  </div>
                }
              }
              @for (t of taps(); track $index) {
                <span class="mark" [style.left.%]="t.x / 10" [style.top.%]="t.y / 10"></span>
              }
            </div>
          }

          @if (p.panel?.blocks?.length) {
            <div
              class="panel"
              [class]="'panel dock-' + (p.panelDock ?? p.panel?.dock ?? 'trailing')"
            >
              @for (b of p.panel!.blocks; track $index) {
                @switch (b['type']) {
                  @case ('heading') {
                    <h3>{{ b['text'] }}</h3>
                  }
                  @case ('title') {
                    <h3>{{ b['text'] }}</h3>
                  }
                  @case ('bullets') {
                    <ul>
                      @for (i of items(b); track $index) {
                        <li>{{ i }}</li>
                      }
                    </ul>
                  }
                  @default {
                    @if (b['text']) {
                      <p>{{ b['text'] }}</p>
                    }
                  }
                }
              }
            </div>
          }

          <div class="overlay">
            @if (p.interaction; as i) {
              <span class="prompt">{{ i.prompt }}</span>
            } @else {
              <span></span>
            }
            @if (p.narration?.script) {
              <span class="caption">{{ p.narration!.script }}</span>
            }
          </div>
          <ul class="sr-only" aria-live="polite">
            @for (line of p.listFallback; track $index) {
              <li>{{ line }}</li>
            }
          </ul>
        </div>

        @if (p.interaction; as i) {
          <section class="activity" aria-label="Activity">
            @if (attempt(); as a) {
              <p class="result" [class.pass]="a.passed" role="status">{{ resultText(a) }}</p>
              @if (!retrying()) {
                <div>
                  <button
                    type="button"
                    class="sf-btn sf-btn--secondary sf-btn--sm"
                    (click)="retry()"
                  >
                    Try again
                  </button>
                </div>
              }
            }
            @if (!attempt() || retrying()) {
              @switch (i.type) {
                @case ('hunt') {
                  <p>Tap each hazard on the scene. {{ taps().length }} marked.</p>
                  <div class="options">
                    <button
                      type="button"
                      class="sf-btn sf-btn--primary"
                      [disabled]="!taps().length || submitting()"
                      (click)="submit({ taps: taps() })"
                    >
                      Check my answer
                    </button>
                    <button
                      type="button"
                      class="sf-btn sf-btn--ghost"
                      [disabled]="!taps().length"
                      (click)="taps.set([])"
                    >
                      Clear marks
                    </button>
                  </div>
                  <!-- Without the scene (screen readers, keyboards): every place in the kit,
                       the same list for every hunt, so it gives nothing away. -->
                  @if (kit()?.anchors?.length) {
                    <details class="hunt-list">
                      <summary>Choose from a list instead</summary>
                      <ul>
                        @for (a of kit()?.anchors ?? []; track a.name) {
                          <li>
                            <label>
                              <input
                                type="checkbox"
                                [checked]="listed(a.region)"
                                (change)="toggleListed(a.region)"
                              />
                              {{ a.description || a.name }}
                            </label>
                          </li>
                        }
                      </ul>
                    </details>
                  }
                }
                @case ('sequence') {
                  <ol class="steps">
                    @for (id of order(); track id; let n = $index; let last = $last) {
                      <li>
                        <span>{{ stepText(id) }}</span>
                        <button
                          type="button"
                          class="sf-btn sf-btn--ghost sf-btn--sm"
                          [disabled]="n === 0"
                          (click)="move(n, -1)"
                          [attr.aria-label]="'Move up: ' + stepText(id)"
                        >
                          ↑
                        </button>
                        <button
                          type="button"
                          class="sf-btn sf-btn--ghost sf-btn--sm"
                          [disabled]="last"
                          (click)="move(n, 1)"
                          [attr.aria-label]="'Move down: ' + stepText(id)"
                        >
                          ↓
                        </button>
                      </li>
                    }
                  </ol>
                  <div>
                    <button
                      type="button"
                      class="sf-btn sf-btn--primary"
                      [disabled]="submitting()"
                      (click)="submit({ order: order() })"
                    >
                      Check the order
                    </button>
                  </div>
                }
                @case ('inspect') {
                  <p>
                    Open every marked spot on the scene. {{ opened().length }} of
                    {{ i.hotspots.length }} opened.
                  </p>
                  @if (detail(); as d) {
                    <p>
                      <strong>{{ d.label ?? d.id }}:</strong> {{ d.detail }}
                    </p>
                  }
                  <div>
                    <button
                      type="button"
                      class="sf-btn sf-btn--primary"
                      [disabled]="opened().length < i.hotspots.length || submitting()"
                      (click)="submit({ opened: opened() })"
                    >
                      Done
                    </button>
                  </div>
                }
                @case ('vote') {
                  <div class="options">
                    @for (o of i.options; track o.id) {
                      <button
                        type="button"
                        class="sf-btn sf-btn--secondary"
                        [disabled]="submitting()"
                        (click)="submit({ optionId: o.id })"
                      >
                        {{ o.text ?? o.id }}
                      </button>
                    }
                  </div>
                }
              }
            }
          </section>
        }

        <div class="nav">
          <button
            type="button"
            class="sf-btn sf-btn--ghost"
            [disabled]="!canGoBack()"
            (click)="back()"
          >
            Back
          </button>
          <button
            type="button"
            class="sf-btn sf-btn--primary"
            [disabled]="!canContinue()"
            (click)="next()"
          >
            {{ atEnd() ? finishLabel() : 'Next' }}
          </button>
        </div>
      </div>
    } @else if (!error()) {
      <p class="sf-sub">Loading the lesson…</p>
    }

    <ng-template #element let-el>
      @switch (el.type) {
        @case ('hotspot') {
          <button
            type="button"
            class="hotspot"
            [class.can-open]="inspecting()"
            [class.opened]="opened().includes(el.id)"
            [disabled]="!inspecting()"
            (click)="open(el, $event)"
            [attr.aria-label]="el.label ?? el.id"
          >
            <i></i>
            @if (el.label) {
              <span>{{ el.label }}</span>
            }
          </button>
        }
        @case ('label') {
          <span class="label">{{ el.text ?? el.label }}</span>
        }
        @default {
          <div class="callout" [class]="'callout tone-' + (el.tone ?? 'none')">
            {{ el.text ?? el.label }}
          </div>
        }
      }
    </ng-template>
  `,
})
export class ImmersiveLessonComponent {
  readonly lessonId = input.required<string>();
  readonly published = input.required<PublishedDeck>();
  readonly finishLabel = input("I've finished the lesson");
  readonly finished = output<void>();

  private readonly builder = inject(BuilderApi);
  private readonly loadRules = inject(LESSON_RULES);

  private rules: LessonRules | null = null;
  private lessonJson = '';
  private outline: LessonOutline | null = null;

  protected readonly error = signal<string | null>(null);
  protected readonly at = signal<Spot | null>(null);
  private readonly attempts = signal<ReadonlyMap<string, BeatAttempt>>(new Map());
  protected readonly taps = signal<{ x: number; y: number }[]>([]);
  protected readonly order = signal<string[]>([]);
  protected readonly opened = signal<string[]>([]);
  protected readonly detail = signal<StageElement | null>(null);
  protected readonly submitting = signal(false);
  protected readonly retrying = signal(false);

  /** The beat plan, plus the hidden elements an answered hunt revealed. */
  protected readonly plan = computed<BeatPlan | null>(() => {
    const at = this.at();
    if (!at || !this.rules) return null;
    let plan: BeatPlan;
    try {
      plan = JSON.parse(this.rules.lessonPlan(this.lessonJson, at.scene, at.beat)) as BeatPlan;
    } catch {
      return null;
    }
    const shown = new Set(plan.visible.map((e) => e.id));
    for (const key of [plan.beatId, plan.reveal]) {
      const extra = (key && this.attempts().get(key)?.reveal) || [];
      for (const e of extra.filter((e) => !shown.has(e.id))) {
        plan.visible.push(e);
        plan.emphasized.push(e.id);
        shown.add(e.id);
      }
    }
    return plan;
  });

  protected readonly kit = computed<SceneKit | null>(() => {
    const ref = this.plan()?.stage.kitRef?.replace(/^kit:/, '');
    return this.published().kits?.find((k) => k.slug === ref) ?? null;
  });

  protected readonly aspect = computed(() => `${(this.kit()?.aspect ?? 1778) / 1000}`);

  /** The camera: zoom about the centre, then move the framed point to the middle. */
  protected readonly framing = computed(() => {
    const name = this.plan()?.camera;
    const cam = this.kit()?.cameras.find((c) => c.name === name) ?? WIDE;
    const s = Math.max(cam.zoom, 1000) / 1000;
    const dx = (0.5 - cam.x / 1000) * s * 100;
    const dy = (0.5 - cam.y / 1000) * s * 100;
    return `translate(${dx}%, ${dy}%) scale(${s})`;
  });

  // --- Panoramas: x is yaw (1000 = a full turn), a quarter turn fills the stage. ------
  protected readonly dragYaw = signal(0);
  private drag: { x: number; yaw: number; width: number; moved: boolean } | null = null;
  private suppressClick = false;

  protected readonly pano = computed(() => this.plan()?.stage.kind === 'panorama');

  private readonly panoCamera = computed(() => {
    const name = this.plan()?.camera;
    return this.kit()?.cameras.find((c) => c.name === name) ?? WIDE;
  });

  protected readonly panoScale = computed(() => Math.max(this.panoCamera().zoom, 1000) / 1000);

  protected readonly horizon = computed(
    () => 50 + ((500 - this.panoCamera().y) / 10) * this.panoScale(),
  );

  private readonly yaw = computed(() => wrap(this.panoCamera().x + this.dragYaw()));

  /** A kit point as a percentage of the stage, the short way round; null when behind. */
  protected panoPoint(x: number, y: number): { x: number; y: number } | null {
    const s = this.panoScale();
    let dx = x - this.yaw();
    dx -= 1000 * Math.round(dx / 1000);
    const at = {
      x: 50 + (dx * 100 * s) / QUARTER_TURN,
      y: 50 + ((y - this.panoCamera().y) / 10) * s,
    };
    return at.x < -20 || at.x > 120 ? null : at;
  }

  protected panoSpot(el: StageElement): { x: number; y: number } | null {
    const r = this.kit()?.anchors.find((a) => a.name === el.anchor)?.region;
    return r ? this.panoPoint(r.x + r.w / 2, r.y + r.h / 2) : null;
  }

  protected dragStart(event: PointerEvent): void {
    if (!this.pano()) return;
    const box = (event.currentTarget as HTMLElement).getBoundingClientRect();
    this.drag = { x: event.clientX, yaw: this.dragYaw(), width: box.width || 1, moved: false };
  }

  protected dragMove(event: PointerEvent): void {
    const d = this.drag;
    if (!d) return;
    const dx = event.clientX - d.x;
    if (Math.abs(dx) > 8) d.moved = true;
    if (d.moved) this.dragYaw.set(d.yaw - (dx / d.width) * (QUARTER_TURN / this.panoScale()));
  }

  protected dragEnd(): void {
    if (this.drag?.moved) this.suppressClick = true;
    this.drag = null;
  }

  protected readonly attempt = computed(() => {
    const id = this.plan()?.beatId;
    return id ? (this.attempts().get(id) ?? null) : null;
  });

  protected readonly hunting = computed(
    () => this.plan()?.interaction?.type === 'hunt' && (!this.attempt() || this.retrying()),
  );
  protected readonly inspecting = computed(() => this.plan()?.interaction?.type === 'inspect');

  protected readonly progress = computed(() => {
    const at = this.at();
    const o = this.outline;
    return at && o && o.total ? Math.round((o.position(at) / o.total) * 100) : 0;
  });

  protected readonly atEnd = computed(() => {
    const at = this.at();
    return !!at && !!this.outline && this.outline.after(at) === null;
  });

  protected readonly canGoBack = computed(() => {
    const at = this.at();
    return !!at && !!this.outline?.before(at);
  });

  /** An activity has to be answered once before moving on. */
  protected readonly canContinue = computed(() => {
    const p = this.plan();
    return !!p && (!p.interaction || !!this.attempt());
  });

  constructor() {
    effect(() => void this.load(this.lessonId(), this.published()));
  }

  private async load(lessonId: string, published: PublishedDeck): Promise<void> {
    this.error.set(null);
    this.at.set(null);
    try {
      const [rules, attempts] = await Promise.all([
        this.loadRules(),
        // Not enrolled yet (403) or nothing answered: start fresh.
        this.builder.beats(lessonId).catch(() => [] as BeatAttempt[]),
      ]);
      if (lessonId !== this.lessonId()) return;
      this.rules = rules;
      this.lessonJson = rules.lessonNormalize(JSON.stringify(published.deck));
      this.outline = new LessonOutline(JSON.parse(this.lessonJson) as ImmersiveLesson);
      this.attempts.set(new Map(attempts.map((a) => [a.beatId, a])));
      this.show(this.outline.first);
      if (!this.outline.first) this.error.set('This lesson has no scenes yet.');
    } catch {
      this.error.set('Could not open this lesson. Please try again.');
    }
  }

  private show(at: Spot | null): void {
    this.at.set(at);
    this.taps.set([]);
    this.opened.set([]);
    this.detail.set(null);
    this.retrying.set(false);
    this.dragYaw.set(0);
    const i = this.plan()?.interaction;
    this.order.set(i?.type === 'sequence' ? i.steps.map((s) => s.id) : []);
  }

  protected next(): void {
    const at = this.at();
    if (!at || !this.outline) return;
    const to = this.outline.after(at);
    if (to) this.show(to);
    else this.finished.emit();
  }

  protected back(): void {
    const at = this.at();
    const to = at && this.outline?.before(at);
    if (to) this.show(to);
  }

  protected spot(el: StageElement): { x: number; y: number } | null {
    const r = this.kit()?.anchors.find((a) => a.name === el.anchor)?.region;
    return r ? { x: (r.x + r.w / 2) / 10, y: (r.y + r.h / 2) / 10 } : null;
  }

  /** The centre of a kit place, as the tap the hunt list sends for it. */
  private centre(r: { x: number; y: number; w: number; h: number }): { x: number; y: number } {
    return { x: Math.round(r.x + r.w / 2) % 1000, y: Math.round(r.y + r.h / 2) };
  }

  protected listed(r: { x: number; y: number; w: number; h: number }): boolean {
    const c = this.centre(r);
    return this.taps().some((t) => t.x === c.x && t.y === c.y);
  }

  protected toggleListed(r: { x: number; y: number; w: number; h: number }): void {
    const c = this.centre(r);
    this.taps.update((t) =>
      this.listed(r) ? t.filter((p) => p.x !== c.x || p.y !== c.y) : t.length >= 60 ? t : [...t, c],
    );
  }

  /** A click on the stage, back to scene thousandths (the camera undone). */
  protected tapStage(event: MouseEvent): void {
    if (this.suppressClick) {
      this.suppressClick = false;
      return;
    }
    if (!this.hunting()) return;
    const box = (event.currentTarget as HTMLElement).getBoundingClientRect();
    if (!box.width || !box.height) return;
    if (this.pano()) {
      const s = this.panoScale();
      const px = (event.clientX - box.left) / box.width - 0.5;
      const py = (event.clientY - box.top) / box.height - 0.5;
      const x = Math.round(wrap(this.yaw() + (px * QUARTER_TURN) / s)) % 1000;
      const y = Math.round(this.panoCamera().y + (py * 1000) / s);
      if (y >= 0 && y <= 1000) this.taps.update((t) => (t.length >= 60 ? t : [...t, { x, y }]));
      return;
    }
    const name = this.plan()?.camera;
    const cam = this.kit()?.cameras.find((c) => c.name === name) ?? WIDE;
    const s = Math.max(cam.zoom, 1000) / 1000;
    const px = (event.clientX - box.left) / box.width;
    const py = (event.clientY - box.top) / box.height;
    const x = Math.round((0.5 + (px - (0.5 - cam.x / 1000) * s - 0.5) / s) * 1000);
    const y = Math.round((0.5 + (py - (0.5 - cam.y / 1000) * s - 0.5) / s) * 1000);
    if (x < 0 || x > 1000 || y < 0 || y > 1000) return;
    this.taps.update((t) => (t.length >= 60 ? t : [...t, { x, y }]));
  }

  protected open(el: StageElement, event: Event): void {
    event.stopPropagation();
    this.detail.set(el);
    this.opened.update((o) => (o.includes(el.id) ? o : [...o, el.id]));
  }

  protected move(index: number, by: number): void {
    this.order.update((o) => {
      const next = [...o];
      [next[index], next[index + by]] = [next[index + by], next[index]];
      return next;
    });
  }

  protected stepText(id: string): string {
    const i = this.plan()?.interaction;
    return (i?.type === 'sequence' && i.steps.find((s) => s.id === id)?.text) || id;
  }

  protected items(block: Record<string, unknown>): string[] {
    const items = block['items'];
    return Array.isArray(items) ? items.map(String) : [];
  }

  protected retry(): void {
    const at = this.at();
    this.show(at);
    this.retrying.set(true);
  }

  protected async submit(answer: Omit<BeatAnswer, 'beatId'>): Promise<void> {
    const beatId = this.plan()?.beatId;
    if (!beatId) return;
    this.submitting.set(true);
    try {
      const result = await this.builder.answerBeat(this.lessonId(), {
        beatId,
        ...answer,
      } as BeatAnswer);
      this.attempts.update((m) => new Map(m).set(beatId, result));
      this.retrying.set(false);
      this.error.set(null);
    } catch {
      this.error.set('Could not send your answer. Please try again.');
    } finally {
      this.submitting.set(false);
    }
  }

  protected resultText(a: BeatAttempt): string {
    const r = a.result;
    const xp = a.xpAwarded ? ` +${a.xpAwarded} XP.` : '';
    switch (a.kind) {
      case 'hunt': {
        const found = (r['found'] as unknown[] | undefined)?.length ?? 0;
        const missed = (r['missed'] as unknown[] | undefined)?.length ?? 0;
        return a.passed
          ? `You found all ${found} hazards.${xp}`
          : `You found ${found} of ${found + missed}. The ones you missed are now shown on the scene.${xp}`;
      }
      case 'sequence':
        return a.passed
          ? `Right order.${xp}`
          : `${r['inPlace'] ?? 0} steps in the right place. The right order: ${((r['correctOrder'] as string[]) ?? []).map((id) => this.stepText(id)).join(', ')}.`;
      case 'inspect':
        return `All spots checked.${xp}`;
      default:
        return 'Your choice is in.';
    }
  }
}
