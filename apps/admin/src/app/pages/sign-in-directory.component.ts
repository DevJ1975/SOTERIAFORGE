import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  PLATFORM_ID,
  computed,
  inject,
  signal,
} from '@angular/core';
import { DatePipe, isPlatformBrowser } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import {
  type DirectorySettings,
  type IdentityProvider,
  type ImportResult,
  type ProviderPreset,
  type ScimToken,
  IdentityService,
  adminErrorMessage,
} from '@assurance/tenant';

type Tab = 'sso' | 'scim' | 'csv';

interface PresetInfo {
  label: string;
  kind: 'oidc' | 'saml';
  help: string;
}

const PRESETS: Record<ProviderPreset, PresetInfo> = {
  microsoft: {
    label: 'Microsoft Entra ID (Microsoft 365)',
    kind: 'oidc',
    help: 'In Entra ID, register an app (single tenant), add the redirect URI below as a Web redirect, and create a client secret. Paste your Directory (tenant) ID, the Application (client) ID and the secret.',
  },
  google: {
    label: 'Google Workspace',
    kind: 'oidc',
    help: 'In Google Cloud console, create an OAuth client ID (Web application, Internal), add the redirect URI below, and paste the client ID and secret.',
  },
  okta: {
    label: 'Okta',
    kind: 'oidc',
    help: 'In Okta, add an OIDC Web App with the redirect URI below. The issuer is your Okta URL, e.g. https://acme.okta.com. You can also use SAML.',
  },
  other: {
    label: 'Other (OpenID Connect or SAML 2.0)',
    kind: 'oidc',
    help: 'Any OpenID Connect provider (issuer, client ID, secret) or SAML 2.0 provider (entity ID, sign-in URL, signing certificate).',
  },
};

function blankProvider(preset: ProviderPreset = 'microsoft'): IdentityProvider {
  return {
    name: preset === 'other' ? 'Company sign-in' : PRESETS[preset].label.split(' (')[0],
    kind: PRESETS[preset].kind,
    preset,
    enabled: true,
    issuer: preset === 'google' ? 'https://accounts.google.com' : '',
    clientId: '',
    clientSecret: '',
    idpEntityId: '',
    idpSsoUrl: '',
    idpCertificate: '',
    emailDomains: [],
    autoCreate: true,
  };
}

const MS_ISSUER = /^https:\/\/login\.microsoftonline\.(com|us)\/([0-9a-f-]{36})\/v2\.0$/i;

/**
 * Sign-in & HR import: company single sign-on (Entra ID, Google, Okta, SAML), SCIM
 * tokens so the company directory loads employees automatically, and a CSV import
 * for HR exports. PIN sign-in for shared devices keeps working alongside all of it.
 */
@Component({
  selector: 'assurance-admin-sign-in-directory',
  standalone: true,
  imports: [DatePipe, FormsModule, ButtonModule, InputTextModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="dir">
      <h1>Sign-in &amp; HR import</h1>
      <p class="dir__lead">
        Let employees sign in with their company account, and load people from your HR system. Field
        workers without email keep signing in with a username and PIN.
      </p>

      <div class="dir__tabs" role="tablist">
        @for (t of tabs; track t.id) {
          <button
            type="button"
            role="tab"
            class="dir__tab"
            [class.dir__tab--active]="tab() === t.id"
            [attr.aria-selected]="tab() === t.id"
            (click)="tab.set(t.id)"
          >
            {{ t.label }}
          </button>
        }
      </div>

      @if (error()) {
        <p class="dir__error" role="alert">{{ error() }}</p>
      }
      @if (notice()) {
        <p class="dir__notice" role="status">{{ notice() }}</p>
      }

      @if (loading()) {
        <p>Loading…</p>
      } @else if (tab() === 'sso') {
        <!-- Company sign-in -->
        @if (!editing()) {
          <div class="dir__card">
            <h2>Sign-in providers</h2>
            @if (providers().length === 0) {
              <p>No company sign-in yet. People sign in with email and password, or a PIN.</p>
            } @else {
              <ul class="dir__list">
                @for (p of providers(); track p.id) {
                  <li>
                    <div>
                      <strong>{{ p.name }}</strong>
                      <span class="dir__muted">
                        {{ p.kind === 'saml' ? 'SAML 2.0' : 'OpenID Connect' }} ·
                        {{ p.emailDomains.join(', ') }} · {{ p.linkedMembers ?? 0 }} linked
                        @if (!p.enabled) {
                          · <em>off</em>
                        }
                      </span>
                    </div>
                    <span class="dir__actions">
                      <p-button
                        label="Edit"
                        severity="secondary"
                        size="small"
                        (onClick)="edit(p)"
                      />
                      <p-button
                        label="Remove"
                        severity="danger"
                        size="small"
                        [text]="true"
                        (onClick)="remove(p)"
                      />
                    </span>
                  </li>
                }
              </ul>
            }
            <div class="dir__row">
              @for (preset of presetKeys; track preset) {
                <p-button
                  [label]="'Add ' + presets[preset].label.split(' (')[0]"
                  severity="secondary"
                  size="small"
                  (onClick)="add(preset)"
                />
              }
            </div>
          </div>

          @if (settings(); as s) {
            <div class="dir__card">
              <h2>Rules</h2>
              <label class="dir__check">
                <input
                  type="checkbox"
                  [ngModel]="s.ssoRequired"
                  (ngModelChange)="patchSettings({ ssoRequired: $event })"
                  [disabled]="providers().length === 0"
                />
                Require company sign-in for everyone with an email
              </label>
              <p class="dir__muted">
                Tenant admins can still use their password (in case the provider is down), and PIN
                sign-in on shared devices is not affected.
              </p>
              <label class="dir__field">
                New people start as
                <select
                  [ngModel]="s.defaultRole"
                  (ngModelChange)="patchSettings({ defaultRole: $event })"
                >
                  <option value="learner">Learner</option>
                  <option value="instructor">Instructor</option>
                </select>
              </label>
              <dl class="dir__urls">
                <dt>Redirect URI (OpenID Connect)</dt>
                <dd>
                  <code>{{ s.oidcRedirectUri }}</code>
                </dd>
                <dt>Reply URL / ACS (SAML)</dt>
                <dd>
                  <code>{{ s.samlAcsUrl }}</code>
                </dd>
              </dl>
            </div>
          }
        } @else {
          <form class="dir__card dir__form" (ngSubmit)="saveProvider()">
            <h2>{{ draft().id ? 'Edit' : 'Add' }} {{ presets[draft().preset].label }}</h2>
            <p class="dir__muted">{{ presets[draft().preset].help }}</p>

            <label class="dir__field">
              Button name
              <input pInputText name="name" [(ngModel)]="draft().name" required />
            </label>

            @if (draft().preset === 'other' || draft().preset === 'okta') {
              <label class="dir__field">
                Protocol
                <select name="kind" [(ngModel)]="draft().kind">
                  <option value="oidc">OpenID Connect</option>
                  <option value="saml">SAML 2.0</option>
                </select>
              </label>
            }

            @if (draft().kind === 'oidc') {
              @if (draft().preset === 'microsoft') {
                <label class="dir__field">
                  Directory (tenant) ID
                  <input
                    pInputText
                    name="directory"
                    [ngModel]="directoryId()"
                    (ngModelChange)="setDirectoryId($event)"
                    placeholder="00000000-0000-0000-0000-000000000000"
                  />
                </label>
              } @else if (draft().preset !== 'google') {
                <label class="dir__field">
                  Issuer URL
                  <input
                    pInputText
                    name="issuer"
                    [(ngModel)]="draft().issuer"
                    placeholder="https://acme.okta.com"
                  />
                </label>
              }
              <label class="dir__field">
                Client (application) ID
                <input pInputText name="clientId" [(ngModel)]="draft().clientId" />
              </label>
              <label class="dir__field">
                Client secret
                <input
                  pInputText
                  name="clientSecret"
                  type="password"
                  autocomplete="off"
                  [(ngModel)]="draft().clientSecret"
                  [placeholder]="draft().hasClientSecret ? 'Saved. Leave blank to keep it.' : ''"
                />
              </label>
              <p class="dir__muted">
                Redirect URI to register: <code>{{ settings()?.oidcRedirectUri }}</code>
              </p>
            } @else {
              <label class="dir__field">
                Identity provider entity ID (issuer)
                <input pInputText name="idpEntityId" [(ngModel)]="draft().idpEntityId" />
              </label>
              <label class="dir__field">
                Sign-in URL (SAML 2.0 endpoint)
                <input pInputText name="idpSsoUrl" [(ngModel)]="draft().idpSsoUrl" />
              </label>
              <label class="dir__field">
                Signing certificate (PEM or base64)
                <textarea
                  name="idpCertificate"
                  rows="5"
                  [(ngModel)]="draft().idpCertificate"
                ></textarea>
              </label>
              <p class="dir__muted">
                Reply URL / ACS: <code>{{ settings()?.samlAcsUrl }}</code>
                @if (draft().samlEntityId) {
                  <br />Entity ID (audience): <code>{{ draft().samlEntityId }}</code> ·
                  <a [href]="draft().samlMetadataUrl" target="_blank" rel="noopener">metadata</a>
                } @else {
                  <br />Save once to get the entity ID and metadata link.
                }
                Turn assertion encryption off; Forge checks the signature.
              </p>
            }

            <label class="dir__field">
              Company email domains (comma separated)
              <input
                pInputText
                name="domains"
                [ngModel]="draft().emailDomains.join(', ')"
                (ngModelChange)="setDomains($event)"
                placeholder="acme.com, acme.co.uk"
              />
            </label>
            <label class="dir__check">
              <input type="checkbox" name="autoCreate" [(ngModel)]="draft().autoCreate" />
              Create a learner account the first time someone from these domains signs in
            </label>
            <label class="dir__check">
              <input type="checkbox" name="enabled" [(ngModel)]="draft().enabled" />
              Show this sign-in button
            </label>

            <div class="dir__row">
              <p-button type="submit" label="Save" [loading]="saving()" />
              <p-button
                label="Cancel"
                severity="secondary"
                [text]="true"
                (onClick)="editing.set(false)"
              />
            </div>
          </form>
        }
      } @else if (tab() === 'scim') {
        <!-- SCIM -->
        <div class="dir__card">
          <h2>Automatic provisioning (SCIM 2.0)</h2>
          <p>
            Connect Microsoft Entra ID, Okta or another directory so new hires appear in Forge,
            changes flow through, and leavers are switched off automatically. Training records are
            always kept.
          </p>
          <dl class="dir__urls">
            <dt>Tenant URL / SCIM base URL</dt>
            <dd>
              <code>{{ settings()?.scimBaseUrl }}</code>
            </dd>
          </dl>
          @if (newToken()) {
            <div class="dir__secret" role="status">
              <strong>Copy this token now. It won't be shown again.</strong>
              <code>{{ newToken() }}</code>
              <p-button label="Copy" size="small" (onClick)="copy(newToken()!)" />
            </div>
          }
          @if (tokens().length) {
            <ul class="dir__list">
              @for (t of tokens(); track t.id) {
                <li>
                  <div>
                    <strong>{{ t.label }}</strong>
                    <span class="dir__muted">
                      {{ t.prefix }}… · made {{ t.createdAt | date: 'mediumDate' }} · last used
                      {{ t.lastUsedAt ? (t.lastUsedAt | date: 'medium') : 'never' }}
                    </span>
                  </div>
                  <p-button
                    label="Revoke"
                    severity="danger"
                    size="small"
                    [text]="true"
                    (onClick)="revoke(t)"
                  />
                </li>
              }
            </ul>
          }
          <div class="dir__row">
            <input pInputText [(ngModel)]="tokenLabel" placeholder="Label, e.g. Entra ID" />
            <p-button label="Create token" (onClick)="createToken()" />
          </div>
          @if (settings(); as s) {
            <label class="dir__check">
              <input
                type="checkbox"
                [ngModel]="s.scimSendInvites"
                (ngModelChange)="patchSettings({ scimSendInvites: $event })"
              />
              Email new people an invite to set a password (leave off when they use company sign-in)
            </label>
          }
          <p class="dir__muted">
            Mapping: userName → email (or username for people without email), employeeNumber,
            department, manager → supervisor, active. A job title that matches a training-matrix
            position gives them that position and its courses.
          </p>
        </div>
      } @else {
        <!-- CSV -->
        <div class="dir__card">
          <h2>Import employees from a CSV file</h2>
          <p>
            Export from ADP, Paycom, UKG, BambooHR or Excel. One row per employee. We read columns
            like Employee ID, Email, First Name, Last Name, Position, Supervisor, Hire Date,
            Department and Status. People without email get a username and PIN.
          </p>
          <p-button
            label="Download the template"
            severity="secondary"
            size="small"
            (onClick)="downloadTemplate()"
          />
          <div class="dir__row">
            <input
              type="file"
              accept=".csv,text/csv"
              (change)="pick($event)"
              aria-label="CSV file"
            />
          </div>
          <label class="dir__check">
            <input type="checkbox" [(ngModel)]="sendInvites" />
            Email an invite to new people with an email address
          </label>
          <label class="dir__check">
            <input type="checkbox" [(ngModel)]="deactivateMissing" />
            Switch off people from an earlier import who aren't in this file
          </label>
          <div class="dir__row">
            <p-button
              label="Preview"
              severity="secondary"
              [disabled]="!file()"
              [loading]="saving()"
              (onClick)="runImport(true)"
            />
            <p-button
              label="Import"
              [disabled]="!file() || !previewed()"
              [loading]="saving()"
              (onClick)="runImport(false)"
            />
          </div>
        </div>

        @if (result(); as r) {
          <div class="dir__card">
            <h2>{{ r.dryRun ? 'Preview (nothing saved yet)' : 'Import finished' }}</h2>
            <p>
              {{ r.created }} new · {{ r.updated }} updated · {{ r.unchanged }} unchanged ·
              {{ r.deactivated }} switched off · {{ r.errors }} with errors
            </p>
            @if (r.unknownColumns.length) {
              <p class="dir__muted">Columns ignored: {{ r.unknownColumns.join(', ') }}</p>
            }
            @if (hasPins()) {
              <p class="dir__secret">
                <strong>New PINs are shown once.</strong> Print or copy them now and hand them to
                each person.
              </p>
            }
            <div class="dir__table-wrap">
              <table class="dir__table">
                <thead>
                  <tr>
                    <th scope="col">Row</th>
                    <th scope="col">Result</th>
                    <th scope="col">Person</th>
                    <th scope="col">Sign-in</th>
                    <th scope="col">Notes</th>
                  </tr>
                </thead>
                <tbody>
                  @for (row of r.rows; track $index) {
                    <tr [class.dir__bad]="row.action === 'error'">
                      <td>{{ row.row || '' }}</td>
                      <td>{{ row.action }}</td>
                      <td>{{ row.name }}</td>
                      <td>
                        {{ row.email || row.username }}
                        @if (row.pin) {
                          <br />PIN <code>{{ row.pin }}</code>
                        }
                      </td>
                      <td>{{ [...row.errors, ...row.warnings].join(' ') }}</td>
                    </tr>
                  }
                </tbody>
              </table>
            </div>
          </div>
        }
      }
    </section>
  `,
  styles: [
    `
      .dir {
        max-width: 960px;
        margin: 0 auto;
        padding: var(--sf-space-5, 1.5rem);
      }
      .dir__lead,
      .dir__muted {
        color: var(--sf-text-muted, #555);
      }
      .dir__muted {
        font-size: 0.875rem;
      }
      .dir__tabs {
        display: flex;
        flex-wrap: wrap;
        gap: 0.25rem;
        margin: 1rem 0;
      }
      .dir__tab {
        min-height: 44px;
        padding: 0 1rem;
        border: 1px solid var(--sf-border, #ccc);
        border-radius: 0.5rem;
        background: var(--sf-surface, #fff);
        font: inherit;
        cursor: pointer;
      }
      .dir__tab--active {
        border-color: var(--sf-ember, #e8590c);
        font-weight: 600;
      }
      .dir__card {
        margin-bottom: 1rem;
        padding: 1rem 1.25rem;
        border: 1px solid var(--sf-border, #ddd);
        border-radius: 0.75rem;
        background: var(--sf-surface, #fff);
      }
      .dir__form,
      .dir__card {
        display: flex;
        flex-direction: column;
        gap: 0.75rem;
      }
      .dir__field {
        display: flex;
        flex-direction: column;
        gap: 0.25rem;
        font-weight: 500;
      }
      .dir__field input,
      .dir__field select,
      .dir__field textarea {
        width: 100%;
        min-height: 40px;
        font: inherit;
      }
      .dir__check {
        display: flex;
        gap: 0.5rem;
        align-items: flex-start;
      }
      .dir__row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem;
        align-items: center;
      }
      .dir__list {
        list-style: none;
        margin: 0;
        padding: 0;
      }
      .dir__list li {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 1rem;
        padding: 0.5rem 0;
        border-bottom: 1px solid var(--sf-border, #eee);
      }
      .dir__list li > div {
        display: flex;
        flex-direction: column;
      }
      .dir__urls code,
      .dir__muted code {
        word-break: break-all;
      }
      .dir__secret {
        display: flex;
        flex-direction: column;
        gap: 0.5rem;
        padding: 0.75rem;
        border-radius: 0.5rem;
        background: var(--sf-warning-soft, #fff4e5);
      }
      .dir__secret code {
        word-break: break-all;
      }
      .dir__error {
        color: var(--sf-danger, #b00020);
      }
      .dir__notice {
        color: var(--sf-success, #1b5e20);
      }
      .dir__table-wrap {
        overflow-x: auto;
      }
      .dir__table {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.875rem;
      }
      .dir__table th,
      .dir__table td {
        padding: 0.375rem 0.5rem;
        border-bottom: 1px solid var(--sf-border, #eee);
        text-align: left;
        vertical-align: top;
      }
      .dir__bad {
        background: var(--sf-danger-soft, #fdecea);
      }
    `,
  ],
})
export class SignInDirectoryComponent implements OnInit {
  private readonly api = inject(IdentityService);
  private readonly isBrowser = isPlatformBrowser(inject(PLATFORM_ID));

  protected readonly presets = PRESETS;
  protected readonly presetKeys = Object.keys(PRESETS) as ProviderPreset[];
  protected readonly tabs: { id: Tab; label: string }[] = [
    { id: 'sso', label: 'Company sign-in' },
    { id: 'scim', label: 'Automatic sync (SCIM)' },
    { id: 'csv', label: 'CSV import' },
  ];

  protected readonly tab = signal<Tab>('sso');
  protected readonly loading = signal(true);
  protected readonly saving = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);

  protected readonly settings = signal<DirectorySettings | null>(null);
  protected readonly providers = signal<IdentityProvider[]>([]);
  protected readonly editing = signal(false);
  protected readonly draft = signal<IdentityProvider>(blankProvider());
  protected readonly directoryId = computed(() => MS_ISSUER.exec(this.draft().issuer)?.[2] ?? '');

  protected readonly tokens = signal<ScimToken[]>([]);
  protected readonly newToken = signal<string | null>(null);
  protected tokenLabel = '';

  protected readonly file = signal<File | null>(null);
  protected readonly previewed = signal(false);
  protected readonly result = signal<ImportResult | null>(null);
  protected readonly hasPins = computed(() => !!this.result()?.rows.some((r) => r.pin));
  protected sendInvites = false;
  protected deactivateMissing = false;

  async ngOnInit(): Promise<void> {
    if (!this.isBrowser) return;
    try {
      const [settings, providers, tokens] = await Promise.all([
        this.api.settings(),
        this.api.providers(),
        this.api.scimTokens(),
      ]);
      this.settings.set(settings);
      this.providers.set(providers);
      this.tokens.set(tokens);
    } catch (err) {
      this.error.set(adminErrorMessage(err, 'Could not load the sign-in settings.'));
    } finally {
      this.loading.set(false);
    }
  }

  // --- providers -------------------------------------------------------------------
  protected add(preset: ProviderPreset): void {
    this.draft.set(blankProvider(preset));
    this.editing.set(true);
    this.clearMessages();
  }

  protected edit(provider: IdentityProvider): void {
    this.draft.set({ ...provider, clientSecret: '', emailDomains: [...provider.emailDomains] });
    this.editing.set(true);
    this.clearMessages();
  }

  protected setDirectoryId(value: string): void {
    const id = value.trim();
    this.draft.update((d) => ({
      ...d,
      issuer: id ? `https://login.microsoftonline.com/${id}/v2.0` : '',
    }));
  }

  protected setDomains(value: string): void {
    const domains = value
      .split(/[,\s]+/)
      .map((d) => d.trim())
      .filter(Boolean);
    this.draft.update((d) => ({ ...d, emailDomains: domains }));
  }

  protected async saveProvider(): Promise<void> {
    this.saving.set(true);
    this.clearMessages();
    try {
      const saved = await this.api.saveProvider(this.draft());
      this.providers.update((list) => {
        const rest = list.filter((p) => p.id !== saved.id);
        return [...rest, saved].sort((a, b) => a.name.localeCompare(b.name));
      });
      this.editing.set(false);
      this.notice.set(`${saved.name} saved. Try it from your sign-in page in a private window.`);
    } catch (err) {
      this.error.set(adminErrorMessage(err, 'Could not save the provider.'));
    } finally {
      this.saving.set(false);
    }
  }

  protected async remove(provider: IdentityProvider): Promise<void> {
    if (!provider.id || !confirm(`Remove ${provider.name}? People keep their accounts.`)) return;
    this.clearMessages();
    try {
      await this.api.deleteProvider(provider.id);
      this.providers.update((list) => list.filter((p) => p.id !== provider.id));
      this.settings.set(await this.api.settings());
    } catch (err) {
      this.error.set(adminErrorMessage(err, 'Could not remove the provider.'));
    }
  }

  protected async patchSettings(patch: Partial<DirectorySettings>): Promise<void> {
    const current = this.settings();
    if (!current) return;
    this.clearMessages();
    try {
      this.settings.set(await this.api.saveSettings({ ...current, ...patch }));
      this.notice.set('Saved.');
    } catch (err) {
      this.error.set(adminErrorMessage(err, 'Could not save.'));
      this.settings.set({ ...current });
    }
  }

  // --- SCIM ------------------------------------------------------------------------
  protected async createToken(): Promise<void> {
    this.clearMessages();
    try {
      const token = await this.api.createScimToken(this.tokenLabel.trim());
      this.newToken.set(token.token ?? null);
      this.tokens.update((list) => [{ ...token, token: undefined }, ...list]);
      this.tokenLabel = '';
    } catch (err) {
      this.error.set(adminErrorMessage(err, 'Could not create a token.'));
    }
  }

  protected async revoke(token: ScimToken): Promise<void> {
    if (!confirm(`Revoke ${token.label}? Sync using it stops right away.`)) return;
    this.clearMessages();
    try {
      await this.api.revokeScimToken(token.id);
      this.tokens.update((list) => list.filter((t) => t.id !== token.id));
    } catch (err) {
      this.error.set(adminErrorMessage(err, 'Could not revoke the token.'));
    }
  }

  protected async copy(text: string): Promise<void> {
    try {
      await navigator.clipboard.writeText(text);
      this.notice.set('Copied.');
    } catch {
      this.notice.set(null);
    }
  }

  // --- CSV -------------------------------------------------------------------------
  protected pick(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.file.set(input.files?.[0] ?? null);
    this.previewed.set(false);
    this.result.set(null);
  }

  protected async runImport(dryRun: boolean): Promise<void> {
    const file = this.file();
    if (!file) return;
    this.saving.set(true);
    this.clearMessages();
    try {
      const result = await this.api.importCsv(file, {
        dryRun,
        sendInvites: this.sendInvites,
        deactivateMissing: this.deactivateMissing,
      });
      this.result.set(result);
      this.previewed.set(dryRun);
      if (!dryRun) this.notice.set('Import finished.');
    } catch (err) {
      this.error.set(adminErrorMessage(err, 'Could not read that file.'));
    } finally {
      this.saving.set(false);
    }
  }

  protected async downloadTemplate(): Promise<void> {
    try {
      const blob = await this.api.template();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'forge-employee-import.csv';
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      this.error.set(adminErrorMessage(err, 'Could not download the template.'));
    }
  }

  private clearMessages(): void {
    this.error.set(null);
    this.notice.set(null);
  }
}
