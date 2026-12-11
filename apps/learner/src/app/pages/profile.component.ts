import {
  ChangeDetectionStrategy,
  Component,
  type ElementRef,
  computed,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { RouterLink } from '@angular/router';
import { AuthService } from '@assurance/auth';
import {
  NotAPicture,
  PictureTooLarge,
  ProfileApi,
  type ApiAvatar,
  shrinkAvatar,
} from '@assurance/lms-core';
import { AVATAR_PRESETS, presetAvatarSrc } from '@assurance/shared';
import { SfAvatarFx, SfIconComponent, initialsOf } from '@assurance/ui';
import { LearnerProfileStore } from '../services/learner-profile.store';

const PHOTO_ACCEPT = 'image/jpeg,image/png,image/webp,image/gif';

/**
 * Your profile: pick an industrial avatar or upload your own photo. Photos are cropped
 * square and shrunk to 512 px in the browser, so only a small JPEG reaches the server.
 */
@Component({
  selector: 'assurance-profile-page',
  standalone: true,
  imports: [SfIconComponent, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h1 class="sf-h1">Your profile</h1>

    <section class="sf-card pf__me" aria-labelledby="pf-name">
      <div
        class="pf__big sf-avfx"
        [class.pf__big--busy]="busy()"
        [class.sf-avfx--photo]="profile.avatar() === 'photo'"
        [attr.data-avfx]="fx.reaction()"
      >
        @if (profile.liveAvatarSrc(); as src) {
          <img [src]="src" alt="Your profile picture" width="112" height="112" />
        } @else {
          <span class="pf__initials" aria-label="No picture yet">{{ initials() }}</span>
        }
      </div>
      <div class="pf__who">
        <h2 class="sf-h2" id="pf-name">{{ profile.displayName() || 'Learner' }}</h2>
        @if (signInId()) {
          <p class="sf-sub">{{ signInId() }}</p>
        }
        <div class="pf__actions">
          <button
            type="button"
            class="sf-btn sf-btn--primary sf-btn--sm"
            [disabled]="busy()"
            (click)="fileInput().nativeElement.click()"
          >
            {{ profile.avatar() === 'photo' ? 'Change photo' : 'Upload a photo' }}
          </button>
          @if (profile.avatar()) {
            <button
              type="button"
              class="sf-btn sf-btn--ghost sf-btn--sm"
              [disabled]="busy()"
              (click)="clear()"
            >
              Use my initials
            </button>
          }
          <input
            #file
            class="sf-visually-hidden"
            type="file"
            [accept]="accept"
            aria-label="Upload a profile photo"
            tabindex="-1"
            (change)="onFile($event)"
          />
        </div>
        <p class="pf__hint">JPEG, PNG, WebP or GIF. We crop it square and shrink it for you.</p>
      </div>
    </section>

    <p class="pf__status" [class.pf__status--error]="!!error()" role="status" aria-live="polite">
      {{ error() || status() }}
    </p>

    <section class="sf-card pf__group" aria-labelledby="pf-headset">
      <h2 class="sf-h3" id="pf-headset">VR headset</h2>
      <p class="pf__hint">
        Do the fire extinguisher trainer on a Meta Quest. Sign the headset in with the code it
        shows.
      </p>
      <a class="sf-btn sf-btn--ghost sf-btn--sm" routerLink="/headset">Link a headset</a>
    </section>

    @for (group of groups; track group.kind) {
      <section class="sf-card pf__group" [attr.aria-labelledby]="'pf-' + group.kind">
        <h2 class="sf-h3" [id]="'pf-' + group.kind">{{ group.title }}</h2>
        <div class="pf__grid" role="radiogroup" [attr.aria-labelledby]="'pf-' + group.kind">
          @for (preset of group.items; track preset.slug) {
            <button
              type="button"
              role="radio"
              class="pf__opt"
              [class.pf__opt--on]="selected() === preset.slug"
              [attr.aria-checked]="selected() === preset.slug"
              [disabled]="busy()"
              (click)="choose(preset.slug, preset.label)"
            >
              <img [src]="src(preset.slug)" alt="" width="96" height="96" loading="lazy" />
              <span class="pf__label">{{ preset.label }}</span>
              @if (selected() === preset.slug) {
                <span class="pf__check" aria-hidden="true"><sf-icon name="check" size="sm" /></span>
              }
            </button>
          }
        </div>
      </section>
    }
  `,
  styles: [
    `
      .pf__me {
        display: flex;
        align-items: center;
        gap: var(--sf-space-6);
        flex-wrap: wrap;
      }
      .pf__big {
        width: 112px;
        height: 112px;
        border-radius: 50%;
        overflow: hidden;
        flex: none;
        box-shadow:
          0 0 0 4px var(--sf-surface),
          0 0 0 6px var(--sf-ember);
        transition: opacity 0.2s;
      }
      .pf__big--busy {
        opacity: 0.55;
      }
      .pf__big img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        display: block;
      }
      .pf__initials {
        display: flex;
        align-items: center;
        justify-content: center;
        width: 100%;
        height: 100%;
        background: linear-gradient(135deg, #5b4636, #2b1d14);
        color: #fff;
        font-size: 40px;
        font-weight: var(--sf-weight-bold);
      }
      .pf__who {
        display: flex;
        flex-direction: column;
        gap: var(--sf-space-2);
        min-width: 0;
      }
      .pf__who .sf-h2,
      .pf__who .sf-sub {
        margin: 0;
      }
      .pf__actions {
        display: flex;
        gap: var(--sf-space-2);
        flex-wrap: wrap;
        margin-top: var(--sf-space-2);
      }
      .pf__hint {
        margin: 0;
        color: var(--sf-muted);
        font-size: var(--sf-text-xs);
      }
      .pf__status {
        min-height: 1.5em;
        margin: var(--sf-space-3) 0;
        color: var(--sf-success-ink);
        font-size: var(--sf-text-sm);
      }
      .pf__status--error {
        color: var(--sf-danger);
      }
      .pf__group {
        margin-bottom: var(--sf-space-5);
      }
      .pf__group .sf-h3 {
        margin: 0 0 var(--sf-space-4);
      }
      .pf__grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(112px, 1fr));
        gap: var(--sf-space-3);
      }
      .pf__opt {
        position: relative;
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: var(--sf-space-2);
        padding: var(--sf-space-3) var(--sf-space-2);
        border: 2px solid transparent;
        border-radius: var(--sf-radius-lg);
        background: var(--sf-cream);
        color: var(--sf-ink);
        font: inherit;
        cursor: pointer;
        transition:
          transform 0.15s,
          border-color 0.15s,
          background 0.15s;
      }
      .pf__opt:hover:not(:disabled) {
        transform: translateY(-2px);
        border-color: var(--sf-line);
        background: var(--sf-surface);
      }
      .pf__opt:focus-visible {
        outline: var(--sf-focus-ring);
        outline-offset: 2px;
      }
      .pf__opt:disabled {
        cursor: progress;
      }
      .pf__opt--on,
      .pf__opt--on:hover:not(:disabled) {
        border-color: var(--sf-ember);
        background: var(--sf-ember-soft);
      }
      .pf__opt img {
        width: 80px;
        height: 80px;
      }
      .pf__label {
        font-size: var(--sf-text-xs);
        font-weight: var(--sf-weight-semibold);
        text-align: center;
      }
      .pf__check {
        position: absolute;
        top: 6px;
        right: 6px;
        display: flex;
        width: 22px;
        height: 22px;
        align-items: center;
        justify-content: center;
        border-radius: 50%;
        background: var(--sf-ember);
        color: #fff;
      }
      @media (prefers-reduced-motion: reduce) {
        .pf__opt {
          transition: none;
        }
        .pf__opt:hover:not(:disabled) {
          transform: none;
        }
      }
    `,
  ],
})
export class ProfileComponent {
  private readonly api = inject(ProfileApi);
  private readonly auth = inject(AuthService);
  protected readonly profile = inject(LearnerProfileStore);
  protected readonly fx = inject(SfAvatarFx);

  protected readonly accept = PHOTO_ACCEPT;
  protected readonly fileInput = viewChild.required<ElementRef<HTMLInputElement>>('file');
  protected readonly groups = [
    {
      kind: 'person',
      title: 'Pick a crew member',
      items: AVATAR_PRESETS.filter((p) => p.kind === 'person'),
    },
    {
      kind: 'icon',
      title: 'Or gear and signs',
      items: AVATAR_PRESETS.filter((p) => p.kind === 'icon'),
    },
  ];

  protected readonly busy = signal(false);
  protected readonly status = signal('');
  protected readonly error = signal('');

  protected readonly initials = computed(() => initialsOf(this.profile.displayName()));
  protected readonly selected = computed(() => {
    const value = this.profile.avatar();
    return value.startsWith('preset:') ? value.slice('preset:'.length) : null;
  });
  protected readonly signInId = computed(() => {
    const member = this.auth.me()?.member;
    return member?.email || member?.username || '';
  });

  protected src(slug: string): string {
    return presetAvatarSrc(slug);
  }

  protected choose(slug: string, label: string): Promise<void> {
    if (this.selected() === slug) return Promise.resolve();
    return this.run(() => this.api.choosePreset(slug), `${label} is your new picture.`);
  }

  protected clear(): Promise<void> {
    return this.run(() => this.api.clear(), 'Back to your initials.');
  }

  protected async onFile(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = ''; // picking the same file again still fires `change`
    if (!file) return;
    await this.run(async () => {
      const { blob, fileName } = await shrinkAvatar(file);
      return this.api.uploadPhoto(blob, fileName);
    }, 'Your photo is your new picture.');
  }

  private async run(action: () => Promise<ApiAvatar>, done: string): Promise<void> {
    this.busy.set(true);
    this.error.set('');
    this.status.set('Saving…');
    try {
      await action();
      await this.auth.reloadMe(); // top bar and this page read /api/me
      this.status.set(done);
      if (this.profile.avatar()) this.fx.celebrate('hello'); // the new picture says hi
    } catch (err) {
      this.status.set('');
      this.error.set(messageFor(err));
    } finally {
      this.busy.set(false);
    }
  }
}

function messageFor(err: unknown): string {
  if (err instanceof NotAPicture || err instanceof PictureTooLarge) return err.message;
  if (err instanceof HttpErrorResponse) {
    const detail = err.error?.file?.[0] ?? err.error?.preset?.[0] ?? err.error?.detail;
    if (typeof detail === 'string') return detail;
    if (err.status === 0) return 'You seem to be offline. Try again when you are connected.';
  }
  return 'That did not save. Please try again.';
}
