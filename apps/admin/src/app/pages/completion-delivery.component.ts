import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import {
  CompletionService,
  type CompletionSettings,
  type CompletionSettingsInput,
  adminErrorMessage,
} from '@assurance/tenant';

/** The first field error of a DRF 400 (`{hrEmails: ['…']}`), or null. */
function fieldError(error: unknown): string | null {
  if (!(error instanceof HttpErrorResponse) || error.status !== 400) return null;
  const body: unknown = error.error;
  if (!body || typeof body !== 'object') return null;
  for (const value of Object.values(body)) {
    const first: unknown = Array.isArray(value) ? value[0] : value;
    if (typeof first === 'string') return first;
  }
  return null;
}

/**
 * What happens when someone finishes a course (docs/completion-delivery.md): the
 * learner's certificate email and wallet card, the supervisor and HR notices, the
 * LinkedIn button, and a signed webhook to another system. Tenant admins only.
 */
@Component({
  selector: 'assurance-admin-completion-delivery',
  standalone: true,
  imports: [FormsModule, RouterLink, ButtonModule, InputTextModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="cd">
      <a routerLink="/">Back to admin</a>
      <h1>When someone finishes a course</h1>
      <p class="cd__lede">
        Forge issues a certificate, a wallet card and a digital badge, updates the training matrix,
        and tells the people below. Each certificate has a code and QR code anyone can check on the
        verify page.
      </p>

      @if (error()) {
        <p role="alert" class="cd__error">{{ error() }}</p>
      }
      @if (notice()) {
        <p role="status" class="cd__notice">{{ notice() }}</p>
      }

      @if (settings(); as s) {
        <form (ngSubmit)="save()" class="cd__form">
          <fieldset class="cd__group">
            <legend>The learner</legend>
            <p class="cd__hint">
              Always emailed their certificate as a PDF (when they have an email address), with a
              link to My certificates.
            </p>
            <label class="cd__check">
              <input type="checkbox" name="card" [(ngModel)]="form.attachWalletCard" />
              <span>Attach the wallet card PDF too (prints at credit-card size).</span>
            </label>
            <label class="cd__check">
              <input type="checkbox" name="linkedin" [(ngModel)]="form.linkedinEnabled" />
              <span>
                Show an "Add to LinkedIn" button on My certificates. LinkedIn opens its own form,
                filled in; the learner decides whether to save it. Forge never posts for anyone.
              </span>
            </label>
            @if (form.linkedinEnabled) {
              <label class="cd__field">
                <span>Your company's LinkedIn page ID (optional)</span>
                <input
                  pInputText
                  name="linkedinOrg"
                  inputmode="numeric"
                  maxlength="20"
                  [(ngModel)]="form.linkedinOrganizationId"
                  placeholder="e.g. 1234567"
                />
                <small
                  >The number in your page's admin address (linkedin.com/company/1234567/admin).
                  With it, the certification shows your logo. Blank: your organization's name is
                  used.</small
                >
              </label>
            }
          </fieldset>

          <fieldset class="cd__group">
            <legend>Their supervisor</legend>
            <label class="cd__check">
              <input type="checkbox" name="supervisor" [(ngModel)]="form.notifySupervisor" />
              <span>
                Email the supervisor set in the training matrix: who finished what, the certificate
                code, and how much of their required training is done.
              </span>
            </label>
          </fieldset>

          <fieldset class="cd__group">
            <legend>HR</legend>
            <label class="cd__field">
              <span>HR email addresses (comma separated, up to 10)</span>
              <input
                pInputText
                name="hr"
                type="text"
                inputmode="email"
                autocomplete="off"
                maxlength="1000"
                [(ngModel)]="form.hrEmails"
                placeholder="hr@yourcompany.com"
              />
            </label>
            <div class="cd__radios" role="radiogroup" aria-label="When HR is told">
              <label class="cd__check">
                <input type="radio" name="hrMode" value="each" [(ngModel)]="form.hrMode" />
                <span>One email per completion</span>
              </label>
              <label class="cd__check">
                <input type="radio" name="hrMode" value="daily" [(ngModel)]="form.hrMode" />
                <span>One summary a day (sent each morning)</span>
              </label>
              <label class="cd__check">
                <input type="radio" name="hrMode" value="off" [(ngModel)]="form.hrMode" />
                <span>Don't email HR</span>
              </label>
            </div>
          </fieldset>

          <fieldset class="cd__group">
            <legend>Your LMS or HR system</legend>
            <p class="cd__hint">
              @if (s.lrsConnected) {
                Your LRS is connected: every completion is sent to it over xAPI with the certificate
                code and check link.
              } @else {
                If your LMS takes xAPI, <a routerLink="/lrs">connect your LRS</a> and completions go
                there with the certificate code.
              }
              For any other system (an HRIS, a non-xAPI LMS, Zapier), add a webhook: Forge POSTs
              each completion to it as JSON, signed so it can tell the message came from Forge.
            </p>
            <label class="cd__field">
              <span>Webhook address (https)</span>
              <input
                pInputText
                name="webhookUrl"
                type="url"
                inputmode="url"
                autocomplete="off"
                maxlength="500"
                [(ngModel)]="form.webhookUrl"
                placeholder="https://hr.yourcompany.com/hooks/forge"
              />
            </label>
            @if (form.webhookUrl.trim()) {
              <label class="cd__field">
                <span>Signing secret</span>
                <input
                  pInputText
                  name="webhookSecret"
                  type="password"
                  autocomplete="new-password"
                  maxlength="200"
                  [(ngModel)]="form.webhookSecret"
                  [placeholder]="s.webhookSecretSet ? 'Saved. Leave blank to keep it.' : ''"
                />
                <small
                  >Forge sends X-Forge-Signature: sha256=HMAC of the body with this secret.</small
                >
              </label>
            }
            @if (s.webhookUrl) {
              <p class="cd__hint" role="status">
                Waiting to send: {{ s.webhookPending }} · Gave up: {{ s.webhookFailed }}
                @if (s.webhookLastError) {
                  · Last problem: {{ s.webhookLastError }}
                }
              </p>
            }
          </fieldset>

          @if (!s.signatureReady) {
            <p class="cd__hint">
              The signature on certificates isn't uploaded yet, so they print a blank signing line.
            </p>
          }

          <div class="cd__actions">
            <p-button type="submit" label="Save" [loading]="busy()" [disabled]="busy()" />
            @if (s.webhookUrl) {
              <p-button
                type="button"
                label="Send a test webhook"
                severity="secondary"
                [disabled]="busy()"
                (onClick)="test()"
              />
            }
          </div>
        </form>
      } @else if (!error()) {
        <p>Loading…</p>
      }
    </section>
  `,
  styles: [
    `
      .cd {
        max-width: 46rem;
        margin: 1.5rem auto;
        padding: 0 1rem 2rem;
      }
      .cd__lede,
      .cd__hint {
        color: var(--sf-ink-2, #4b5563);
      }
      .cd__error {
        color: var(--sf-danger, #c0392b);
      }
      .cd__notice {
        color: var(--sf-success, #14724c);
      }
      .cd__form {
        display: grid;
        gap: 1rem;
      }
      .cd__group {
        border: 1px solid var(--sf-line, #e6e1d8);
        border-radius: 0.75rem;
        padding: 1rem 1.25rem;
        margin: 0;
        display: grid;
        gap: 0.75rem;
        min-width: 0;
      }
      .cd__group legend {
        font-weight: 700;
        padding: 0 0.35rem;
      }
      .cd__group p {
        margin: 0;
      }
      .cd__check {
        display: flex;
        gap: 0.6rem;
        align-items: flex-start;
        min-height: 44px;
      }
      .cd__check input {
        margin-top: 0.2rem;
        width: 1.15rem;
        height: 1.15rem;
        flex: none;
      }
      .cd__field {
        display: grid;
        gap: 0.35rem;
      }
      .cd__field input {
        width: 100%;
        min-height: 44px;
      }
      .cd__field small {
        color: var(--sf-ink-2, #4b5563);
      }
      .cd__radios {
        display: grid;
        gap: 0.25rem;
      }
      .cd__actions {
        display: flex;
        flex-wrap: wrap;
        gap: 0.75rem;
      }
    `,
  ],
})
export class CompletionDeliveryComponent implements OnInit {
  private readonly api = inject(CompletionService);

  protected readonly settings = signal<CompletionSettings | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);
  protected readonly busy = signal(false);
  protected form: CompletionSettingsInput & { webhookSecret: string } = {
    notifySupervisor: true,
    hrEmails: '',
    hrMode: 'each',
    attachWalletCard: true,
    linkedinEnabled: true,
    linkedinOrganizationId: '',
    webhookUrl: '',
    webhookSecret: '',
  };

  async ngOnInit(): Promise<void> {
    try {
      this.load(await this.api.settings());
    } catch (err) {
      this.error.set(adminErrorMessage(err, 'Could not load the settings.'));
    }
  }

  private load(s: CompletionSettings): void {
    this.settings.set(s);
    this.form = {
      notifySupervisor: s.notifySupervisor,
      hrEmails: s.hrEmails,
      hrMode: s.hrMode,
      attachWalletCard: s.attachWalletCard,
      linkedinEnabled: s.linkedinEnabled,
      linkedinOrganizationId: s.linkedinOrganizationId,
      webhookUrl: s.webhookUrl,
      webhookSecret: '',
    };
  }

  protected async save(): Promise<void> {
    this.busy.set(true);
    this.error.set(null);
    this.notice.set(null);
    try {
      this.load(
        await this.api.saveSettings({ ...this.form, webhookUrl: this.form.webhookUrl.trim() }),
      );
      this.notice.set('Saved. This applies to courses finished from now on.');
    } catch (err) {
      this.error.set(fieldError(err) ?? adminErrorMessage(err, 'Could not save the settings.'));
    } finally {
      this.busy.set(false);
    }
  }

  protected async test(): Promise<void> {
    this.busy.set(true);
    this.error.set(null);
    this.notice.set(null);
    try {
      const result = await this.api.testWebhook();
      if (result.ok) this.notice.set(result.message);
      else this.error.set(result.message);
    } catch (err) {
      this.error.set(fieldError(err) ?? adminErrorMessage(err, 'Could not send the test.'));
    } finally {
      this.busy.set(false);
    }
  }
}
