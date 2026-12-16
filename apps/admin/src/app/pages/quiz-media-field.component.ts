import {
  ChangeDetectionStrategy,
  Component,
  effect,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { AuthoringApi, authoringErrorMessage } from '@assurance/lms-core';

/** A quiz picture or clip as the editor holds it; null when there is none. */
export interface MediaValue {
  src: string;
  /** Pictures only: what it shows, in plain words. */
  alt?: string;
}

const ASSET_REF = /^asset:([0-9a-f-]{36})$/i;

/**
 * One picture (with its description) or one read-aloud clip on a quiz question, answer
 * or matching item: upload a file, or paste an `asset:` ref or https link.
 *
 * Pictures make a quiz work for learners who read little. The description is required
 * because a screen reader says it and the Listen button reads it for picture answers;
 * the hint asks authors not to give the answer away in it.
 */
@Component({
  selector: 'assurance-quiz-media-field',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="qm">
      <span class="qm__label">{{ label() }}</span>
      @if (value(); as v) {
        @if (kind() === 'image') {
          @if (preview(); as src) {
            <img class="qm__thumb" [src]="src" [alt]="v.alt || ''" />
          }
          <input
            class="qm__alt"
            type="text"
            maxlength="300"
            [value]="v.alt ?? ''"
            placeholder="What the picture shows (read aloud; don't give the answer away)"
            [attr.aria-label]="label() + ': description'"
            (input)="setAlt($any($event.target).value)"
          />
        } @else {
          @if (preview(); as src) {
            <audio class="qm__audio" controls [src]="src"></audio>
          } @else {
            <span class="qm__ref">{{ v.src }}</span>
          }
        }
        <button type="button" class="qm__remove" (click)="changed.emit(null)">
          Remove {{ kind() === 'image' ? 'picture' : 'clip' }}
        </button>
      } @else {
        <label class="qm__upload">
          {{ uploading() ? 'Uploading…' : kind() === 'image' ? 'Upload picture' : 'Upload clip' }}
          <input
            type="file"
            [accept]="kind() === 'image' ? 'image/*' : 'audio/*'"
            [disabled]="uploading()"
            (change)="upload($event)"
          />
        </label>
        <input
          class="qm__paste"
          type="text"
          placeholder="or paste asset:… / https://…"
          [attr.aria-label]="label() + ': link'"
          (change)="paste($any($event.target).value)"
        />
      }
      @if (error()) {
        <span class="qm__error" role="alert">{{ error() }}</span>
      }
    </div>
  `,
  styles: [
    `
      .qm {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 0.5rem;
        font-size: 0.85rem;
      }
      .qm__label {
        font-weight: 600;
      }
      .qm__thumb {
        width: 72px;
        height: 54px;
        object-fit: cover;
        border-radius: 4px;
        border: 1px solid #e5e7eb;
      }
      .qm__alt {
        flex: 1 1 18rem;
        min-height: 2.25rem;
        padding: 0 0.5rem;
      }
      .qm__paste {
        flex: 0 1 16rem;
        min-height: 2.25rem;
        padding: 0 0.5rem;
      }
      .qm__upload {
        display: inline-flex;
        align-items: center;
        min-height: 2.25rem;
        padding: 0 0.75rem;
        border: 1px solid #d1d5db;
        border-radius: 0.375rem;
        cursor: pointer;
      }
      .qm__upload input {
        position: absolute;
        width: 1px;
        height: 1px;
        opacity: 0;
      }
      .qm__upload:focus-within {
        outline: 2px solid #2563eb;
      }
      .qm__remove {
        background: none;
        border: 0;
        color: #b00020;
        text-decoration: underline;
        cursor: pointer;
      }
      .qm__error {
        color: #b00020;
      }
      .qm__audio {
        height: 2.25rem;
      }
    `,
  ],
})
export class QuizMediaFieldComponent {
  private readonly api = inject(AuthoringApi);

  readonly kind = input<'image' | 'audio'>('image');
  readonly label = input('Picture');
  readonly value = input<MediaValue | null>(null);
  readonly changed = output<MediaValue | null>();

  readonly uploading = signal(false);
  readonly error = signal<string | null>(null);
  readonly preview = signal<string | null>(null);

  constructor() {
    effect(() => void this.loadPreview(this.value()?.src ?? ''));
  }

  async upload(event: Event): Promise<void> {
    const file = (event.target as HTMLInputElement).files?.[0];
    if (!file) return;
    this.uploading.set(true);
    this.error.set(null);
    try {
      const asset = await this.api.uploadAsset(file, file.name);
      this.changed.emit({ src: asset.assetRef, ...(this.kind() === 'image' ? { alt: '' } : {}) });
    } catch (err) {
      this.error.set(authoringErrorMessage(err, 'Upload failed'));
    } finally {
      this.uploading.set(false);
    }
  }

  paste(raw: string): void {
    const src = raw.trim();
    if (!src) return;
    // Same rule the server enforces: an uploaded file or an https link, nothing else.
    if (!ASSET_REF.test(src) && !/^https:\/\/\S+$/i.test(src)) {
      this.error.set('Use an uploaded file (asset:…) or an https:// link.');
      return;
    }
    this.error.set(null);
    this.changed.emit({ src, ...(this.kind() === 'image' ? { alt: '' } : {}) });
  }

  setAlt(alt: string): void {
    const v = this.value();
    if (v) this.changed.emit({ ...v, alt });
  }

  private async loadPreview(src: string): Promise<void> {
    if (!src) {
      this.preview.set(null);
      return;
    }
    if (src.startsWith('https://')) {
      this.preview.set(src);
      return;
    }
    const asset = ASSET_REF.exec(src);
    if (!asset) return;
    try {
      const { url } = await this.api.assetUrl(asset[1]);
      if (this.value()?.src === src) this.preview.set(url);
    } catch {
      this.preview.set(null);
    }
  }
}
