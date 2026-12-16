import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { BrandingService, adminErrorMessage } from '@assurance/tenant';
import { TenantService } from '@assurance/auth';
import { ThemeService } from '@assurance/ui';
import type { Branding } from '@assurance/shared';

interface BrandingForm {
  logoUrl: string;
  faviconUrl: string;
  fontFamily: string;
  emailFromName: string;
  emailLanguage: '' | 'en' | 'es';
  colorPrimary: string;
  colorSurface: string;
  colorAccent: string;
  colorText: string;
  colorTextMuted: string;
}

function formToBranding(form: BrandingForm): Branding {
  return {
    logoUrl: form.logoUrl || undefined,
    faviconUrl: form.faviconUrl || undefined,
    fontFamily: form.fontFamily || undefined,
    emailFromName: form.emailFromName || undefined,
    emailLanguage: form.emailLanguage || undefined,
    // The API rejects blank token values, so a cleared colour is simply left out.
    colors: Object.fromEntries(
      Object.entries({
        '--assurance-color-primary': form.colorPrimary,
        '--assurance-color-surface': form.colorSurface,
        '--assurance-color-accent': form.colorAccent,
        '--assurance-color-text': form.colorText,
        '--assurance-color-text-muted': form.colorTextMuted,
      }).filter(([, value]) => value.trim() !== ''),
    ),
  };
}

@Component({
  selector: 'assurance-admin-branding',
  standalone: true,
  imports: [FormsModule, ButtonModule, InputTextModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="branding">
      <h1>Branding</h1>

      @if (loading()) {
        <p>Loading branding…</p>
      } @else {
        <div class="branding__form">
          <!-- URLs -->
          <div class="branding__field">
            <label for="logoUrl">Logo URL</label>
            <input
              id="logoUrl"
              pInputText
              type="text"
              placeholder="https://…"
              [(ngModel)]="form().logoUrl"
              (ngModelChange)="patchForm('logoUrl', $event)"
            />
          </div>
          <div class="branding__field">
            <label for="faviconUrl">Favicon URL</label>
            <input
              id="faviconUrl"
              pInputText
              type="text"
              placeholder="https://…"
              [(ngModel)]="form().faviconUrl"
              (ngModelChange)="patchForm('faviconUrl', $event)"
            />
          </div>
          <div class="branding__field">
            <label for="fontFamily">Font Family</label>
            <input
              id="fontFamily"
              pInputText
              type="text"
              placeholder="Inter, sans-serif"
              [(ngModel)]="form().fontFamily"
              (ngModelChange)="patchForm('fontFamily', $event)"
            />
          </div>
          <div class="branding__field">
            <label for="emailFromName">Email From Name</label>
            <input
              id="emailFromName"
              pInputText
              type="text"
              placeholder="Acme Learning"
              [(ngModel)]="form().emailFromName"
              (ngModelChange)="patchForm('emailFromName', $event)"
            />
          </div>

          <div class="branding__field">
            <label for="emailLanguage">Email language</label>
            <select
              id="emailLanguage"
              [ngModel]="form().emailLanguage"
              (ngModelChange)="patchForm('emailLanguage', $event)"
              data-testid="email-language"
            >
              <option value="">English (default)</option>
              <option value="es">Español</option>
            </select>
            <small class="branding__hint">
              Invites, password resets, reminders and notices go out in this language. You can pick
              a different one for a person on the People page.
            </small>
          </div>

          <!-- Colors -->
          <div class="branding__colors">
            <h2>Colors</h2>
            <div class="branding__color-row">
              <label for="colorPrimary">Primary</label>
              <input
                id="colorPrimary"
                type="color"
                [(ngModel)]="form().colorPrimary"
                (ngModelChange)="patchForm('colorPrimary', $event)"
                aria-label="Primary color"
              />
              <input
                pInputText
                type="text"
                [ngModel]="form().colorPrimary"
                (ngModelChange)="patchForm('colorPrimary', $event)"
                aria-label="Primary color hex"
              />
            </div>
            <div class="branding__color-row">
              <label for="colorSurface">Surface</label>
              <input
                id="colorSurface"
                type="color"
                [(ngModel)]="form().colorSurface"
                (ngModelChange)="patchForm('colorSurface', $event)"
                aria-label="Surface color"
              />
              <input
                pInputText
                type="text"
                [ngModel]="form().colorSurface"
                (ngModelChange)="patchForm('colorSurface', $event)"
                aria-label="Surface color hex"
              />
            </div>
            <div class="branding__color-row">
              <label for="colorAccent">Accent</label>
              <input
                id="colorAccent"
                type="color"
                [(ngModel)]="form().colorAccent"
                (ngModelChange)="patchForm('colorAccent', $event)"
                aria-label="Accent color"
              />
              <input
                pInputText
                type="text"
                [ngModel]="form().colorAccent"
                (ngModelChange)="patchForm('colorAccent', $event)"
                aria-label="Accent color hex"
              />
            </div>
            <div class="branding__color-row">
              <label for="colorText">Text</label>
              <input
                id="colorText"
                type="color"
                [(ngModel)]="form().colorText"
                (ngModelChange)="patchForm('colorText', $event)"
                aria-label="Text color"
              />
              <input
                pInputText
                type="text"
                [ngModel]="form().colorText"
                (ngModelChange)="patchForm('colorText', $event)"
                aria-label="Text color hex"
              />
            </div>
            <div class="branding__color-row">
              <label for="colorTextMuted">Text Muted</label>
              <input
                id="colorTextMuted"
                type="color"
                [(ngModel)]="form().colorTextMuted"
                (ngModelChange)="patchForm('colorTextMuted', $event)"
                aria-label="Text muted color"
              />
              <input
                pInputText
                type="text"
                [ngModel]="form().colorTextMuted"
                (ngModelChange)="patchForm('colorTextMuted', $event)"
                aria-label="Text muted color hex"
              />
            </div>
          </div>

          <!-- Actions -->
          <div class="branding__actions">
            <p-button label="Preview" severity="secondary" (onClick)="preview()" />
            <p-button label="Save" [loading]="saving()" (onClick)="save()" />
          </div>

          @if (saveError()) {
            <p class="branding__error">{{ saveError() }}</p>
          }
          @if (saveSuccess()) {
            <p class="branding__success">Branding saved successfully.</p>
          }
        </div>
      }
    </section>
  `,
  styles: [
    `
      .branding {
        max-width: 48rem;
        margin: 2rem auto;
        padding: 0 1rem;
      }
      .branding__form {
        display: flex;
        flex-direction: column;
        gap: 1rem;
      }
      .branding__field {
        display: flex;
        flex-direction: column;
        gap: 0.25rem;
      }
      .branding__field select {
        min-height: 2.75rem;
        border: 1px solid #d1d5db;
        border-radius: 0.5rem;
        padding: 0 0.75rem;
        background: #fff;
        font: inherit;
      }
      .branding__hint {
        color: #4b5563;
        font-size: 0.8rem;
      }
      .branding__field label {
        font-weight: 500;
        font-size: 0.875rem;
      }
      .branding__colors h2 {
        font-size: 1rem;
        margin-bottom: 0.5rem;
      }
      .branding__color-row {
        display: flex;
        align-items: center;
        gap: 0.75rem;
        margin-bottom: 0.5rem;
      }
      .branding__color-row label {
        width: 6rem;
        font-size: 0.875rem;
        font-weight: 500;
      }
      .branding__color-row input[type='color'] {
        width: 2.5rem;
        height: 2.5rem;
        border: 1px solid #d1d5db;
        border-radius: 0.25rem;
        padding: 0;
        cursor: pointer;
      }
      .branding__actions {
        display: flex;
        gap: 0.75rem;
        margin-top: 0.5rem;
      }
      .branding__error {
        color: #b00020;
      }
      .branding__success {
        color: #166534;
      }
    `,
  ],
})
export class BrandingComponent implements OnInit {
  private readonly brandingService = inject(BrandingService);
  private readonly themeService = inject(ThemeService);
  private readonly tenantService = inject(TenantService);

  protected readonly loading = signal(true);
  protected readonly saving = signal(false);
  protected readonly saveError = signal<string | null>(null);
  protected readonly saveSuccess = signal(false);

  protected readonly form = signal<BrandingForm>({
    logoUrl: '',
    faviconUrl: '',
    fontFamily: '',
    emailFromName: '',
    emailLanguage: '',
    colorPrimary: '#DC481B',
    colorSurface: '#ffffff',
    colorAccent: '#F69A3C',
    colorText: '#1B1E23',
    colorTextMuted: '#6b7280',
  });

  ngOnInit(): void {
    void this.loadBranding();
  }

  protected patchForm(field: keyof BrandingForm, value: string): void {
    this.form.set({ ...this.form(), [field]: value });
  }

  private async loadBranding(): Promise<void> {
    const tid = this.tenantService.tenantId();
    if (!tid) {
      this.loading.set(false);
      return;
    }
    try {
      const b = await this.brandingService.getBranding();
      if (b) {
        const colors = b.colors ?? {};
        this.form.set({
          logoUrl: b.logoUrl ?? '',
          faviconUrl: b.faviconUrl ?? '',
          fontFamily: b.fontFamily ?? '',
          emailFromName: b.emailFromName ?? '',
          emailLanguage: b.emailLanguage ?? '',
          colorPrimary: colors['--assurance-color-primary'] ?? '#DC481B',
          colorSurface: colors['--assurance-color-surface'] ?? '#ffffff',
          colorAccent: colors['--assurance-color-accent'] ?? '#F69A3C',
          colorText: colors['--assurance-color-text'] ?? '#1B1E23',
          colorTextMuted: colors['--assurance-color-text-muted'] ?? '#6b7280',
        });
      }
    } catch {
      // No branding yet (or the API is unreachable): start from the defaults.
    } finally {
      this.loading.set(false);
    }
  }

  protected preview(): void {
    this.themeService.applyBranding(formToBranding(this.form()));
  }

  protected async save(): Promise<void> {
    const tid = this.tenantService.tenantId();
    if (!tid) return;
    this.saving.set(true);
    this.saveError.set(null);
    this.saveSuccess.set(false);
    try {
      await this.brandingService.updateBranding(tid, formToBranding(this.form()));
      this.saveSuccess.set(true);
    } catch (err) {
      this.saveError.set(adminErrorMessage(err, 'Save failed'));
    } finally {
      this.saving.set(false);
    }
  }
}
