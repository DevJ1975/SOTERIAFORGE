import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { TextareaModule } from 'primeng/textarea';
import {
  type ApiLesson,
  AuthoringApi,
  type KeyPoint,
  type LessonScenario,
  type LessonUpdate,
  authoringErrorMessage,
} from '@assurance/lms-core';
import { CONTENT_TYPES, type ContentType } from '@assurance/shared';

export interface PickerOption {
  label: string;
  value: string;
}

/** Lesson types the server scores against a forge-sim scenario (`AU_CONTENT_TYPES`). */
const SIMULATOR_TYPES: readonly ContentType[] = ['cmi5', 'unity'];

/** Same cap as `Lesson.transcript` on the server. */
export const TRANSCRIPT_MAX = 100_000;

/**
 * Reads the scenario editor's text. Accepts a bare forge-sim scenario, or the
 * `{scenario, presentation}` wrapper the API also takes, and returns an error line
 * instead when the text isn't a JSON object.
 */
export function parseScenario(text: string): LessonScenario | string {
  let value: unknown;
  try {
    value = JSON.parse(text);
  } catch {
    return 'The scenario is not valid JSON.';
  }
  const isObject = (v: unknown): v is Record<string, unknown> =>
    !!v && typeof v === 'object' && !Array.isArray(v);
  if (!isObject(value)) return 'The scenario must be a JSON object.';
  if ('scenario' in value && !('steps' in value)) {
    const { scenario, presentation = null } = value;
    if (!isObject(scenario)) return '"scenario" must be a JSON object.';
    if (presentation !== null && !isObject(presentation)) {
      return '"presentation" must be a JSON object.';
    }
    return { scenario, presentation };
  }
  return { scenario: value, presentation: null };
}

function scenarioText(value: LessonScenario): string {
  return JSON.stringify(value.presentation ? value : value.scenario, null, 2);
}

/**
 * Add/edit form for one lesson. Emits the API write shape; the parent saves it
 * so list state stays in one place. Package (SCORM/cmi5) lessons have immutable
 * content on the server, so only their metadata is editable here.
 */
@Component({
  selector: 'assurance-admin-lesson-form',
  standalone: true,
  imports: [FormsModule, ButtonModule, InputTextModule, SelectModule, TextareaModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="lesson-form">
      <div class="lesson-form__row">
        <input
          pInputText
          type="text"
          placeholder="Lesson title"
          [(ngModel)]="title"
          aria-label="Lesson title"
        />
        @if (!locked) {
          <p-select
            [options]="contentTypeOptions"
            [(ngModel)]="contentType"
            placeholder="Content type"
            aria-label="Content type"
          />
        }
        <input
          pInputText
          type="number"
          min="0"
          step="1"
          placeholder="Est. minutes"
          [(ngModel)]="estimatedMinutes"
          aria-label="Estimated minutes to complete"
          class="lesson-form__small"
        />
        <input
          pInputText
          type="number"
          min="0"
          max="1000"
          step="1"
          placeholder="XP"
          [(ngModel)]="xpReward"
          aria-label="XP reward"
          class="lesson-form__small"
        />
      </div>

      @if (!locked) {
        <div class="lesson-form__row">
          @if (contentType === 'game') {
            <p-select
              [options]="gameOptions()"
              [(ngModel)]="gameId"
              placeholder="Select game"
              aria-label="Select game"
            />
          } @else if (contentType === 'quiz') {
            <p class="lesson-form__hint">Pick the quiz below.</p>
          } @else {
            <input
              pInputText
              type="text"
              placeholder="External URL (https://…)"
              [(ngModel)]="externalUrl"
              aria-label="External URL"
            />
            <input
              pInputText
              type="text"
              placeholder="Asset ref (asset:…)"
              [(ngModel)]="assetRef"
              aria-label="Asset ref"
            />
            @if (contentType === 'video') {
              <label class="lesson-form__upload">
                Upload video
                <input
                  type="file"
                  accept="video/*"
                  (change)="upload($event)"
                  aria-label="Upload video file"
                />
              </label>
            }
          }
        </div>
        <div class="lesson-form__row">
          <p-select
            [options]="quizOptions()"
            [(ngModel)]="quizId"
            [showClear]="contentType !== 'quiz'"
            [placeholder]="
              contentType === 'quiz' ? 'Select quiz' : 'Knowledge-check quiz (optional)'
            "
            aria-label="Select quiz"
          />
        </div>
      }

      <div class="lesson-form__row">
        <input
          pInputText
          type="text"
          placeholder="Framework tags (comma separated)"
          [(ngModel)]="frameworkTags"
          aria-label="Framework tags"
        />
      </div>

      <label class="lesson-form__field">
        <strong>Transcript</strong>
        <span class="lesson-form__hint">
          The narration script or transcript, shown to learners alongside the lesson. Plain text or
          Markdown.
        </span>
        <textarea
          pTextarea
          rows="6"
          [maxlength]="transcriptMax"
          placeholder="Paste the transcript here…"
          [(ngModel)]="transcript"
          aria-label="Transcript"
        ></textarea>
      </label>

      @if (!locked && isSimulator()) {
        <div class="lesson-form__field">
          <strong>Simulator scenario</strong>
          @if (!scenarioEditable()) {
            <p class="lesson-form__hint">
              Save this lesson as a {{ contentType }} lesson first, then edit it again to attach the
              simulator scenario its runs are scored against.
            </p>
          } @else if (scenarioLoading()) {
            <p class="lesson-form__hint">Loading the scenario…</p>
          } @else {
            <span class="lesson-form__hint">
              @if (scenarioAttached()) {
                A scenario is attached. Runs already under way keep the version they started with.
              } @else {
                No scenario yet. Paste a forge-sim scenario (JSON) or load a
                <code>.scenario.json</code> file.
              }
              It is saved separately from the lesson.
            </span>
            <textarea
              pTextarea
              rows="10"
              class="lesson-form__code"
              placeholder='{ "id": "…", "steps": [ … ] }'
              [ngModel]="scenarioText()"
              (ngModelChange)="scenarioText.set($event)"
              aria-label="Simulator scenario JSON"
            ></textarea>
            <div class="lesson-form__row">
              <label class="lesson-form__upload">
                Load from file
                <input
                  type="file"
                  accept=".json,application/json"
                  (change)="loadScenarioFile($event)"
                  aria-label="Load scenario file"
                />
              </label>
              <p-button
                label="Save scenario"
                size="small"
                [loading]="scenarioBusy()"
                [disabled]="scenarioBusy() || !scenarioText().trim()"
                (onClick)="saveScenario()"
              />
              @if (scenarioAttached()) {
                <p-button
                  label="Remove scenario"
                  severity="danger"
                  size="small"
                  [text]="true"
                  [disabled]="scenarioBusy()"
                  (onClick)="removeScenario()"
                />
              }
            </div>
          }
          @if (scenarioError()) {
            <p class="lesson-form__error">{{ scenarioError() }}</p>
          }
          @if (scenarioNotice()) {
            <p class="lesson-form__notice" role="status">{{ scenarioNotice() }}</p>
          }
        </div>
      }

      <div class="lesson-form__keypoints">
        <strong>Key points</strong>
        @for (kp of keyPoints(); track $index; let i = $index) {
          <div class="lesson-form__row">
            <input
              pInputText
              type="text"
              placeholder="Title"
              [ngModel]="kp.title"
              (ngModelChange)="setKeyPoint(i, 'title', $event)"
              [attr.aria-label]="'Key point ' + (i + 1) + ' title'"
            />
            <input
              pInputText
              type="text"
              placeholder="Detail"
              [ngModel]="kp.body"
              (ngModelChange)="setKeyPoint(i, 'body', $event)"
              [attr.aria-label]="'Key point ' + (i + 1) + ' detail'"
            />
            <p-button
              icon="pi pi-times"
              severity="danger"
              size="small"
              [text]="true"
              (onClick)="removeKeyPoint(i)"
              aria-label="Remove key point"
            />
          </div>
        }
        <p-button
          label="Add key point"
          severity="secondary"
          size="small"
          (onClick)="addKeyPoint()"
        />
      </div>

      @if (error()) {
        <p class="lesson-form__error">{{ error() }}</p>
      }
      <div class="lesson-form__row">
        <p-button
          [label]="lesson() ? 'Save lesson' : 'Add lesson'"
          [loading]="busy()"
          [disabled]="!canSave()"
          (onClick)="save()"
        />
        <p-button label="Cancel" severity="secondary" (onClick)="cancelled.emit()" />
      </div>
    </div>
  `,
  styles: [
    `
      .lesson-form {
        display: flex;
        flex-direction: column;
        gap: 0.75rem;
        padding: 0.75rem;
        border: 1px dashed #d1d5db;
        border-radius: 0.5rem;
      }
      .lesson-form__row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.75rem;
        align-items: center;
      }
      .lesson-form__small {
        width: 7rem;
      }
      .lesson-form__keypoints {
        display: flex;
        flex-direction: column;
        gap: 0.5rem;
      }
      .lesson-form__hint {
        color: #6b7280;
        font-size: 0.8125rem;
        margin: 0;
      }
      .lesson-form__upload {
        display: flex;
        flex-direction: column;
        font-size: 0.8125rem;
        color: #6b7280;
      }
      .lesson-form__error {
        color: #b00020;
        margin: 0;
      }
      .lesson-form__field {
        display: flex;
        flex-direction: column;
        gap: 0.375rem;
      }
      .lesson-form__code {
        font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
        font-size: 0.8125rem;
      }
      .lesson-form__notice {
        color: #047857;
        margin: 0;
      }
    `,
  ],
})
export class LessonFormComponent implements OnInit {
  /** The lesson being edited, or null to add a new one. */
  readonly lesson = input<ApiLesson | null>(null);
  readonly quizOptions = input<PickerOption[]>([]);
  readonly gameOptions = input<PickerOption[]>([]);
  /** Set while the parent is saving. */
  readonly saving = input(false);

  /** Full payload for a new lesson; metadata only for a package lesson. */
  readonly saved = output<LessonUpdate>();
  readonly cancelled = output<void>();

  private readonly api = inject(AuthoringApi);

  protected readonly contentTypeOptions = CONTENT_TYPES.map((t) => ({ label: t, value: t }));
  protected readonly keyPoints = signal<KeyPoint[]>([]);
  protected readonly uploading = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly transcriptMax = TRANSCRIPT_MAX;

  protected readonly scenarioText = signal('');
  protected readonly scenarioAttached = signal(false);
  protected readonly scenarioLoading = signal(false);
  protected readonly scenarioBusy = signal(false);
  protected readonly scenarioError = signal<string | null>(null);
  protected readonly scenarioNotice = signal<string | null>(null);

  protected title = '';
  protected contentType: ContentType = 'video';
  protected externalUrl = '';
  protected assetRef = '';
  protected gameId: string | null = null;
  protected quizId: string | null = null;
  protected estimatedMinutes: number | null = null;
  protected xpReward: number | null = null;
  protected frameworkTags = '';
  protected transcript = '';
  protected locked = false;

  protected busy(): boolean {
    return this.saving() || this.uploading();
  }

  ngOnInit(): void {
    const l = this.lesson();
    if (!l) return;
    this.title = l.title;
    this.contentType = l.contentType;
    this.externalUrl = l.externalUrl;
    this.assetRef = l.contentType === 'game' ? '' : l.assetRef;
    this.gameId = l.contentType === 'game' ? l.assetRef || null : null;
    this.quizId = l.quiz?.id ?? null;
    this.estimatedMinutes = l.estimatedMinutes;
    this.xpReward = l.xpReward;
    this.frameworkTags = l.frameworkTags.join(', ');
    this.transcript = l.transcript ?? '';
    this.keyPoints.set(l.keyPoints.map((k) => ({ title: k.title, body: k.body ?? '' })));
    this.locked = l.standardsManaged === true;
    if (this.scenarioEditable()) void this.loadScenario();
  }

  protected isSimulator(): boolean {
    return SIMULATOR_TYPES.includes(this.contentType);
  }

  /** The server only takes a scenario on a saved, authored cmi5 or Unity lesson. */
  protected scenarioEditable(): boolean {
    const l = this.lesson();
    return (
      !!l &&
      !this.locked &&
      SIMULATOR_TYPES.includes(l.contentType) &&
      this.contentType === l.contentType
    );
  }

  private async loadScenario(): Promise<void> {
    const l = this.lesson();
    if (!l) return;
    this.scenarioLoading.set(true);
    try {
      const found = await this.api.lessonScenario(l.id);
      this.scenarioAttached.set(!!found);
      this.scenarioText.set(found ? scenarioText(found) : '');
    } catch (err) {
      this.scenarioError.set(authoringErrorMessage(err, 'Failed to load the scenario'));
    } finally {
      this.scenarioLoading.set(false);
    }
  }

  protected async loadScenarioFile(event: Event): Promise<void> {
    const file = (event.target as HTMLInputElement).files?.[0];
    if (!file) return;
    this.scenarioNotice.set(null);
    try {
      const text = await file.text();
      const parsed = parseScenario(text);
      // Pretty-print a valid file; leave a broken one as-is so the author can fix it.
      this.scenarioText.set(typeof parsed === 'string' ? text : scenarioText(parsed));
      this.scenarioError.set(typeof parsed === 'string' ? parsed : null);
    } catch {
      this.scenarioError.set('Could not read that file.');
    }
  }

  protected async saveScenario(): Promise<void> {
    const l = this.lesson();
    if (!l || this.scenarioBusy()) return;
    this.scenarioNotice.set(null);
    const parsed = parseScenario(this.scenarioText());
    if (typeof parsed === 'string') {
      this.scenarioError.set(parsed);
      return;
    }
    this.scenarioBusy.set(true);
    this.scenarioError.set(null);
    try {
      await this.api.saveLessonScenario(l.id, parsed);
      this.scenarioAttached.set(true);
      this.scenarioText.set(scenarioText(parsed));
      this.scenarioNotice.set('Scenario saved.');
    } catch (err) {
      this.scenarioError.set(authoringErrorMessage(err, 'Failed to save the scenario'));
    } finally {
      this.scenarioBusy.set(false);
    }
  }

  protected async removeScenario(): Promise<void> {
    const l = this.lesson();
    if (!l || this.scenarioBusy()) return;
    this.scenarioBusy.set(true);
    this.scenarioError.set(null);
    this.scenarioNotice.set(null);
    try {
      await this.api.removeLessonScenario(l.id);
      this.scenarioAttached.set(false);
      this.scenarioText.set('');
      this.scenarioNotice.set('Scenario removed.');
    } catch (err) {
      this.scenarioError.set(authoringErrorMessage(err, 'Failed to remove the scenario'));
    } finally {
      this.scenarioBusy.set(false);
    }
  }

  protected canSave(): boolean {
    if (this.busy() || !this.title.trim()) return false;
    if (this.locked) return true;
    if (this.contentType === 'quiz') return !!this.quizId;
    if (this.contentType === 'game') return !!this.gameId;
    return true;
  }

  protected addKeyPoint(): void {
    this.keyPoints.update((list) => [...list, { title: '', body: '' }]);
  }

  protected removeKeyPoint(index: number): void {
    this.keyPoints.update((list) => list.filter((_, i) => i !== index));
  }

  protected setKeyPoint(index: number, field: keyof KeyPoint, value: string): void {
    this.keyPoints.update((list) =>
      list.map((k, i) => (i === index ? { ...k, [field]: value } : k)),
    );
  }

  protected async upload(event: Event): Promise<void> {
    const file = (event.target as HTMLInputElement).files?.[0];
    if (!file) return;
    this.uploading.set(true);
    this.error.set(null);
    try {
      const asset = await this.api.uploadAsset(file, file.name);
      this.assetRef = asset.assetRef;
      // The player prefers the external URL, so the upload only wins when it is cleared.
      this.externalUrl = '';
    } catch (err) {
      this.error.set(authoringErrorMessage(err, 'Upload failed'));
    } finally {
      this.uploading.set(false);
    }
  }

  protected save(): void {
    if (!this.canSave()) return;
    const input: LessonUpdate = {
      title: this.title.trim(),
      estimatedMinutes:
        this.estimatedMinutes != null && this.estimatedMinutes >= 0
          ? Math.floor(this.estimatedMinutes)
          : null,
      xpReward: this.xpReward != null && this.xpReward >= 0 ? Math.floor(this.xpReward) : 0,
      frameworkTags: this.frameworkTags
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean),
      keyPoints: this.keyPoints().filter((k) => k.title.trim()),
      transcript: this.transcript.trim() ? this.transcript : '',
    };
    // Package content is immutable server-side, so a locked lesson sends metadata only.
    if (!this.locked) {
      input.contentType = this.contentType;
      input.quizId = this.quizId || null;
      if (this.contentType === 'game') {
        input.assetRef = this.gameId ?? '';
        input.externalUrl = '';
      } else if (this.contentType === 'quiz') {
        input.assetRef = '';
        input.externalUrl = '';
      } else {
        input.assetRef = this.assetRef.trim();
        input.externalUrl = this.externalUrl.trim();
      }
    }
    this.saved.emit(input);
  }
}
