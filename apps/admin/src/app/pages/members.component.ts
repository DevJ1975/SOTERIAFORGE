import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  PLATFORM_ID,
  inject,
  signal,
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { TableModule } from 'primeng/table';
import { SelectModule } from 'primeng/select';
import {
  type ApiMember,
  type EmailLanguage,
  type InviteEmailOutcome,
  MemberAdminService,
  type PinResult,
  adminErrorMessage,
} from '@assurance/tenant';
import { type Role, ROLES } from '@assurance/shared';

const INVITE_ROLES: readonly Role[] = ROLES.filter(
  (r) => r !== 'superadmin' && r !== 'b2c_customer',
);

/** Email language choices. '' follows the organization's default (Branding). */
export const LANGUAGE_OPTIONS: { label: string; value: EmailLanguage }[] = [
  { label: 'Organization default', value: '' },
  { label: 'English', value: 'en' },
  { label: 'Español', value: 'es' },
];

/** Shown under an invited person's status: did the invite email get there? */
export const INVITE_EMAIL_LABELS: Record<string, string> = {
  queued: 'Invite email queued',
  sent: 'Invite email sent',
  failed: 'Invite email failed',
  suppressed: 'Invite email blocked (address bounced before)',
  bounced: 'Invite email bounced',
};

/** What the admin sees right after inviting or resending. */
export const INVITE_OUTCOME_NOTES: Record<InviteEmailOutcome, string> = {
  sent: 'Invite emailed. The link below works too, if you want to send it yourself.',
  queued:
    'The invite email is queued and goes out within a few minutes. You can also send the link below yourself.',
  not_configured:
    'Email isn’t set up on the server yet, so nothing was emailed. Send them the link below.',
  no_email: 'They have no email address. Send them the link below.',
};

@Component({
  selector: 'assurance-admin-members',
  standalone: true,
  imports: [FormsModule, ButtonModule, InputTextModule, TableModule, SelectModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="members">
      <h1>Members</h1>

      <!-- Invite Form -->
      <div class="members__invite">
        <h2>Invite Member</h2>
        <div class="members__invite-form">
          <input
            pInputText
            type="email"
            placeholder="Email address"
            [(ngModel)]="inviteEmail"
            aria-label="Email address"
          />
          <input
            pInputText
            type="text"
            placeholder="Display name (optional)"
            [(ngModel)]="inviteDisplayName"
            aria-label="Display name"
          />
          <p-select
            [options]="roleOptions"
            [(ngModel)]="inviteRole"
            placeholder="Select role"
            aria-label="Role"
          />
          <p-select
            [options]="languageOptions"
            [(ngModel)]="inviteLanguage"
            aria-label="Email language"
            data-testid="invite-language"
          />
          <p-button
            label="Invite"
            [loading]="inviting()"
            [disabled]="!inviteEmail || !inviteRole"
            (onClick)="invite()"
          />
        </div>
        @if (inviteError()) {
          <p class="members__error">{{ inviteError() }}</p>
        }
        @if (inviteNote()) {
          <p class="members__hint" data-testid="invite-note">{{ inviteNote() }}</p>
        }
        @if (inviteLink()) {
          <!-- Folded away when Forge emailed it: the link is then only a fallback. -->
          <details
            class="members__invite-link"
            [open]="!inviteEmailed()"
            data-testid="invite-fallback"
          >
            <summary>Send the link yourself instead</summary>
            <a [href]="inviteLink()" target="_blank" rel="noopener">{{ inviteLink() }}</a>
          </details>
        }
      </div>

      <!-- Field workers without email: username + PIN -->
      <div class="members__invite">
        <h2>Add Field Worker</h2>
        <p class="members__hint">
          For learners without email. They sign in on the learner portal's Username &amp; PIN tab.
          Leave username or PIN blank to have one made up.
        </p>
        <div class="members__invite-form">
          <input
            pInputText
            type="text"
            placeholder="Full name"
            [(ngModel)]="workerName"
            aria-label="Full name"
          />
          <input
            pInputText
            type="text"
            placeholder="Username (optional)"
            autocapitalize="none"
            spellcheck="false"
            [(ngModel)]="workerUsername"
            aria-label="Username"
          />
          <input
            pInputText
            type="text"
            inputmode="numeric"
            maxlength="6"
            placeholder="6-digit PIN (optional)"
            [(ngModel)]="workerPin"
            aria-label="PIN"
          />
          <input
            pInputText
            type="email"
            placeholder="Email (optional)"
            [(ngModel)]="workerEmail"
            aria-label="Worker email"
          />
          <p-button
            label="Add worker"
            [loading]="addingWorker()"
            [disabled]="!workerName.trim()"
            (onClick)="addWorker()"
          />
        </div>
        @if (workerError()) {
          <p class="members__error">{{ workerError() }}</p>
        }
      </div>

      @if (pinResult(); as result) {
        <div class="members__pin-result" role="status">
          <p>
            <strong>{{ result.member.displayName || result.member.username }}</strong> signs in
            with:
          </p>
          <dl>
            <dt>Username</dt>
            <dd>
              <code>{{ result.member.username }}</code>
            </dd>
            <dt>PIN</dt>
            <dd>
              <code>{{ result.pin }}</code>
            </dd>
            <dt>Sign in at</dt>
            <dd>
              <a [href]="result.signInUrl" target="_blank" rel="noopener">{{ result.signInUrl }}</a>
            </dd>
          </dl>
          <p class="members__hint">
            Hand this over now: the PIN isn't shown again. You can always reset it.
          </p>
          <p-button
            label="Done"
            severity="secondary"
            size="small"
            (onClick)="pinResult.set(null)"
          />
        </div>
      }

      @if (actionError()) {
        <p class="members__error" role="alert">{{ actionError() }}</p>
      }

      <!-- Members Table -->
      @if (loading()) {
        <p>Loading members…</p>
      } @else if (loadError()) {
        <p class="members__error">{{ loadError() }}</p>
      } @else {
        <p-table
          [value]="members()"
          [paginator]="members().length > 10"
          [rows]="10"
          styleClass="p-datatable-sm"
        >
          <ng-template pTemplate="header">
            <tr>
              <th>Name</th>
              <th>Sign-in</th>
              <th>Role</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </ng-template>
          <ng-template pTemplate="body" let-m>
            <tr>
              <td>{{ m.displayName || '—' }}</td>
              <td>
                @if (m.email) {
                  <div>{{ m.email }}</div>
                }
                @if (m.hasPin) {
                  <div class="members__pin">
                    {{ m.username }} · PIN
                    @if (m.pinLocked) {
                      <span class="members__tag">PIN locked</span>
                    }
                  </div>
                }
              </td>
              <td>
                <p-select
                  [options]="roleOptions"
                  [ngModel]="m.role"
                  (ngModelChange)="changeRole(m, $event)"
                  aria-label="Change role"
                />
              </td>
              <td>
                {{ m.status }}
                @if (m.status === 'invited' && m.inviteEmail) {
                  <div
                    class="members__mail members__mail--{{ m.inviteEmail.status }}"
                    data-testid="invite-email"
                    [attr.title]="m.inviteEmail.error || null"
                  >
                    {{ inviteEmailLabel(m.inviteEmail.status) }}
                  </div>
                }
                @if (m.email) {
                  <select
                    class="members__lang"
                    [ngModel]="m.emailLanguage ?? ''"
                    (ngModelChange)="changeLanguage(m, $event)"
                    aria-label="Email language"
                    data-testid="member-language"
                  >
                    @for (o of languageOptions; track o.value) {
                      <option [value]="o.value">{{ o.label }}</option>
                    }
                  </select>
                }
              </td>
              <td>
                <div class="members__row-actions">
                  @if (m.status === 'invited' && m.email) {
                    <p-button
                      label="Resend invite"
                      icon="pi pi-send"
                      size="small"
                      [loading]="resending() === m.id"
                      (onClick)="resendInvite(m)"
                      data-testid="resend-invite"
                    />
                  }
                  @if (m.status === 'deactivated') {
                    <p-button
                      label="Reactivate"
                      severity="secondary"
                      size="small"
                      (onClick)="reactivate(m)"
                    />
                  } @else {
                    <p-button
                      label="Deactivate"
                      severity="danger"
                      size="small"
                      [disabled]="m.status === 'invited'"
                      (onClick)="deactivate(m)"
                    />
                  }
                  @if (m.role === 'learner' && m.status !== 'deactivated') {
                    <p-button
                      [label]="m.hasPin ? 'Reset PIN' : 'Give PIN'"
                      severity="secondary"
                      size="small"
                      (onClick)="resetPin(m)"
                    />
                  }
                  @if (m.hasPin && m.email) {
                    <p-button
                      label="Turn off PIN"
                      severity="secondary"
                      size="small"
                      (onClick)="clearPin(m)"
                    />
                  }
                  @if (m.email && m.status !== 'deactivated') {
                    <p-button
                      label="Reset sign-in"
                      severity="secondary"
                      size="small"
                      [attr.title]="
                        'Lost device: removes authenticator app and fingerprint/face passkeys'
                      "
                      (onClick)="resetSignIn(m)"
                    />
                  }
                  <p-button
                    label="Export data"
                    severity="secondary"
                    size="small"
                    (onClick)="exportData(m)"
                  />
                </div>
              </td>
            </tr>
          </ng-template>
          <ng-template pTemplate="emptymessage">
            <tr>
              <td colspan="5">No members found.</td>
            </tr>
          </ng-template>
        </p-table>
      }
    </section>
  `,
  styles: [
    `
      .members {
        max-width: 72rem;
        margin: 2rem auto;
        padding: 0 1rem;
      }
      .members__invite {
        background: var(--assurance-color-surface, #fff);
        border: 1px solid #e5e7eb;
        border-radius: 0.5rem;
        padding: 1.25rem;
        margin-bottom: 2rem;
      }
      .members__invite-form {
        display: flex;
        flex-wrap: wrap;
        gap: 0.75rem;
        align-items: flex-end;
        margin-top: 0.75rem;
      }
      .members__error {
        color: #b00020;
        margin-top: 0.5rem;
      }
      .members__row-actions {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem;
      }
      .members__hint {
        margin: 0.25rem 0 0;
        color: #4b5563;
        font-size: 0.875rem;
      }
      .members__pin {
        color: #4b5563;
        font-size: 0.875rem;
      }
      .members__tag {
        margin-left: 0.25rem;
        padding: 0 0.375rem;
        border-radius: 0.25rem;
        background: #fef3c7;
        color: #92400e;
        font-size: 0.75rem;
        font-weight: 600;
      }
      .members__pin-result {
        margin-bottom: 2rem;
        padding: 1rem 1.25rem;
        border: 1px solid #bbf7d0;
        border-radius: 0.5rem;
        background: #f0fdf4;
      }
      .members__pin-result dl {
        display: grid;
        grid-template-columns: max-content 1fr;
        gap: 0.25rem 1rem;
        margin: 0.5rem 0;
      }
      .members__pin-result dt {
        font-weight: 600;
      }
      .members__pin-result dd {
        margin: 0;
        word-break: break-all;
      }
      .members__pin-result code {
        font-size: 1.125rem;
      }
      .members__mail {
        font-size: 0.8rem;
        font-weight: 600;
      }
      .members__mail--sent {
        color: #166534;
      }
      .members__mail--queued {
        color: #92400e;
      }
      .members__mail--failed,
      .members__mail--bounced,
      .members__mail--suppressed {
        color: #b00020;
      }
      .members__lang {
        display: block;
        margin-top: 0.25rem;
        font-size: 0.8rem;
        border: 1px solid #d1d5db;
        border-radius: 0.25rem;
        padding: 0.1rem 0.25rem;
        background: #fff;
      }
      .members__invite-link {
        margin-top: 0.75rem;
        padding: 0.5rem;
        background: #f0fdf4;
        border-radius: 0.25rem;
        word-break: break-all;
      }
    `,
  ],
})
export class MembersComponent implements OnInit {
  private readonly memberAdmin = inject(MemberAdminService);
  private readonly platformId = inject(PLATFORM_ID);

  protected readonly roleOptions = INVITE_ROLES.map((r) => ({ label: r, value: r }));
  protected readonly languageOptions = LANGUAGE_OPTIONS;

  protected readonly members = signal<ApiMember[]>([]);
  protected readonly loading = signal(false);
  protected readonly loadError = signal<string | null>(null);
  protected readonly actionError = signal<string | null>(null);

  protected inviteEmail = '';
  protected inviteDisplayName = '';
  protected inviteRole: Role | null = null;
  protected readonly inviting = signal(false);
  protected readonly inviteError = signal<string | null>(null);
  protected readonly inviteLink = signal<string | null>(null);
  protected inviteLanguage: EmailLanguage = '';
  /** Whether the invite email went out, shown above the link. */
  protected readonly inviteNote = signal<string | null>(null);
  /** Whether the last invite was emailed (sent or queued), so the link is only a fallback. */
  protected readonly inviteEmailed = signal(false);
  /** The member whose invite is being resent (spinner on their button). */
  protected readonly resending = signal<string | null>(null);

  protected workerName = '';
  protected workerUsername = '';
  protected workerPin = '';
  protected workerEmail = '';
  protected readonly addingWorker = signal(false);
  protected readonly workerError = signal<string | null>(null);
  /** The last PIN handed out, shown once. */
  protected readonly pinResult = signal<PinResult | null>(null);

  ngOnInit(): void {
    void this.loadMembers();
  }

  private async loadMembers(): Promise<void> {
    this.loading.set(true);
    this.loadError.set(null);
    try {
      this.members.set(await this.memberAdmin.listMembers());
    } catch (err) {
      this.loadError.set(adminErrorMessage(err, 'Failed to load members'));
    } finally {
      this.loading.set(false);
    }
  }

  protected async invite(): Promise<void> {
    if (!this.inviteEmail || !this.inviteRole) return;
    this.inviting.set(true);
    this.inviteError.set(null);
    this.inviteLink.set(null);
    this.inviteNote.set(null);
    try {
      const result = await this.memberAdmin.inviteMember({
        email: this.inviteEmail,
        role: this.inviteRole,
        displayName: this.inviteDisplayName || undefined,
        emailLanguage: this.inviteLanguage,
      });
      this.inviteLink.set(result.inviteLink);
      this.inviteNote.set(result.email ? INVITE_OUTCOME_NOTES[result.email] : null);
      this.inviteEmailed.set(result.email === 'sent' || result.email === 'queued');
      this.inviteEmail = '';
      this.inviteDisplayName = '';
      this.inviteRole = null;
      await this.loadMembers();
    } catch (err) {
      this.inviteError.set(adminErrorMessage(err, 'Invite failed'));
    } finally {
      this.inviting.set(false);
    }
  }

  protected async addWorker(): Promise<void> {
    if (!this.workerName.trim()) return;
    this.addingWorker.set(true);
    this.workerError.set(null);
    this.pinResult.set(null);
    try {
      const result = await this.memberAdmin.addPinMember({
        displayName: this.workerName.trim(),
        username: this.workerUsername.trim() || undefined,
        pin: this.workerPin.trim() || undefined,
        email: this.workerEmail.trim() || undefined,
      });
      this.pinResult.set(result);
      this.workerName = '';
      this.workerUsername = '';
      this.workerPin = '';
      this.workerEmail = '';
      await this.loadMembers();
    } catch (err) {
      this.workerError.set(adminErrorMessage(err, 'Could not add the worker'));
    } finally {
      this.addingWorker.set(false);
    }
  }

  /** A new, generated PIN: ends their sessions and clears any PIN lock. */
  protected async resetPin(member: ApiMember): Promise<void> {
    this.pinResult.set(null);
    await this.run(async () => {
      this.pinResult.set(await this.memberAdmin.resetMemberPin(member.id));
    }, 'PIN reset failed');
  }

  protected async clearPin(member: ApiMember): Promise<void> {
    await this.run(() => this.memberAdmin.clearMemberPin(member.id), 'Could not turn off the PIN');
  }

  /**
   * A new invite link, emailed again (wrong spam folder, expired link, typo fixed).
   * The old link stops working, so the new one is shown at the top to copy too.
   */
  protected async resendInvite(member: ApiMember): Promise<void> {
    this.resending.set(member.id);
    this.inviteError.set(null);
    try {
      const result = await this.memberAdmin.resendInvite(member.id);
      this.inviteLink.set(result.inviteLink);
      this.inviteNote.set(result.email ? INVITE_OUTCOME_NOTES[result.email] : null);
      this.inviteEmailed.set(result.email === 'sent' || result.email === 'queued');
      await this.loadMembers();
    } catch (err) {
      this.actionError.set(adminErrorMessage(err, 'Could not resend the invite'));
    } finally {
      this.resending.set(null);
    }
  }

  protected async changeLanguage(member: ApiMember, language: EmailLanguage): Promise<void> {
    await this.run(
      () => this.memberAdmin.setMemberEmailLanguage(member.id, language),
      'Could not change the email language',
    );
  }

  protected inviteEmailLabel(status: string): string {
    return INVITE_EMAIL_LABELS[status] ?? status;
  }

  protected async changeRole(member: ApiMember, role: Role): Promise<void> {
    await this.run(() => this.memberAdmin.setMemberRole(member.id, role), 'Role change failed');
  }

  /** Lost device: clears two-step sign-in and passkeys, and signs them out everywhere. */
  protected async resetSignIn(member: ApiMember): Promise<void> {
    await this.run(() => this.memberAdmin.resetMemberSignIn(member.id), 'Could not reset sign-in');
  }

  protected async deactivate(member: ApiMember): Promise<void> {
    await this.run(() => this.memberAdmin.deactivateMember(member.id), 'Deactivation failed');
  }

  protected async reactivate(member: ApiMember): Promise<void> {
    await this.run(() => this.memberAdmin.reactivateMember(member.id), 'Reactivation failed');
  }

  /** Downloads everything Forge holds about the member as a JSON file. */
  protected async exportData(member: ApiMember): Promise<void> {
    this.actionError.set(null);
    try {
      const data = await this.memberAdmin.exportMember(member.id);
      if (!isPlatformBrowser(this.platformId)) return;
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `member-${member.id}.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      this.actionError.set(adminErrorMessage(err, 'Export failed'));
    }
  }

  private async run(action: () => Promise<unknown>, fallback: string): Promise<void> {
    this.actionError.set(null);
    try {
      await action();
    } catch (err) {
      this.actionError.set(adminErrorMessage(err, fallback));
    }
    // Reload either way so the table shows the server's truth (e.g. a rejected role change).
    await this.loadMembers();
  }
}
