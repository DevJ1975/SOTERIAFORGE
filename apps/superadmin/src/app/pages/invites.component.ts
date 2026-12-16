import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  ViewChild,
  computed,
  inject,
  signal,
} from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule, NgForm } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { apiErrorMessage } from '../services/api-error';
import {
  type DemoResetResult,
  type InviteLink,
  type InviteList,
  type InviteRole,
  type InviteRow,
  InvitesService,
} from '../services/invites.service';
import { type TenantRow, TenantsService } from '../services/tenants.service';

export const ROLE_LABELS: Record<string, string> = {
  tenant_admin: 'Admin',
  instructor: 'Instructor / supervisor',
  learner: 'Learner',
  demo_tester: 'Demo tester',
};

const ROLE_HINTS: Record<string, string> = {
  tenant_admin: 'Runs the organization in the admin app: people, courses, reports.',
  instructor: 'Teaches live classes and signs off practicals; sees their crews.',
  learner: 'Takes courses in the learner app.',
  demo_tester:
    'Someone trying the demo: sees the admin and learner apps, can’t add or change people, no authenticator app needed. Access ends after the days you pick.',
};

const EMAIL_NOTES: Record<string, string> = {
  sent: 'The invite email went out. Nothing else to do: they set a password from the email.',
  queued:
    'The invite email is queued and goes out within a few minutes (Forge retries on its own). Nothing else to do.',
  not_configured:
    'Email isn’t set up on the server yet, so no email went out. Copy the link and send it yourself (text, chat or your own email).',
  skipped: 'No email sent. Copy the link and send it yourself.',
  no_email: 'They have no email address. Copy the link and send it yourself.',
};

/** What the newest invite email did, in a word or two, for the waiting list. */
export const INVITE_EMAIL_LABELS: Record<string, string> = {
  queued: 'email queued',
  sent: 'email sent',
  failed: 'email failed',
  suppressed: 'email blocked (address bounced before)',
  bounced: 'email bounced',
};

/** Superadmin: invite anyone to any organization, and reset the demo. */
@Component({
  selector: 'assurance-superadmin-invites',
  standalone: true,
  imports: [DatePipe, FormsModule, ButtonModule, InputTextModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="invites">
      <header>
        <h1>Invite people</h1>
        <p class="invites__lede">
          Add someone to any organization with the role they need. They get a link to set a
          password; send it by email or copy and paste it anywhere.
        </p>
      </header>

      <div class="invites__card">
        <label class="invites__field">
          <span>Organization</span>
          <select
            name="tenant"
            [ngModel]="tenantId()"
            (ngModelChange)="pickTenant($event)"
            data-testid="tenant"
          >
            @for (t of tenants(); track t.id) {
              <option [value]="t.id">
                {{ t.name }} ({{ t.id }}){{ t.plan === 'demo' ? ' · demo' : '' }}
              </option>
            }
          </select>
        </label>

        <form class="invites__form" (ngSubmit)="send()" #form="ngForm">
          <label class="invites__field">
            <span>Email</span>
            <input
              pInputText
              type="email"
              name="email"
              autocomplete="off"
              inputmode="email"
              required
              [(ngModel)]="email"
              data-testid="email"
            />
          </label>
          <label class="invites__field">
            <span>Name <small>(optional)</small></span>
            <input pInputText type="text" name="name" [(ngModel)]="displayName" />
          </label>

          <fieldset class="invites__roles">
            <legend>Role</legend>
            @for (r of roles(); track r) {
              <label class="invites__role" [class.invites__role--on]="role === r">
                <input type="radio" name="role" [value]="r" [(ngModel)]="role" />
                <span>
                  <strong>{{ label(r) }}</strong>
                  <small>{{ hint(r) }}</small>
                </span>
              </label>
            }
          </fieldset>

          <label class="invites__field invites__field--short">
            <span>Email language</span>
            <select name="emailLanguage" [(ngModel)]="emailLanguage" data-testid="language">
              <option value="">Organization default</option>
              <option value="en">English</option>
              <option value="es">Español</option>
            </select>
          </label>

          @if (role === 'demo_tester') {
            <label class="invites__field invites__field--short">
              <span>Access lasts</span>
              <select name="days" [(ngModel)]="accessDays">
                @for (d of dayOptions; track d) {
                  <option [ngValue]="d">{{ d }} days</option>
                }
              </select>
            </label>
          }

          <label class="invites__check">
            <input type="checkbox" name="sendEmail" [(ngModel)]="sendEmail" />
            <span>
              Also email the invite
              @if (list() && !list()!.emailDelivers) {
                <small>(email isn’t set up on the server yet, so you’ll copy the link)</small>
              }
            </span>
          </label>

          <p-button
            type="submit"
            label="Create invite"
            icon="pi pi-user-plus"
            [loading]="busy()"
            [disabled]="!email || !tenantId()"
          />
        </form>

        @if (error()) {
          <p class="invites__error" role="alert">{{ error() }}</p>
        }

        @if (result(); as r) {
          <div class="invites__result" data-testid="result">
            <p class="invites__result-head">
              <i class="pi pi-check-circle" aria-hidden="true"></i>
              {{ emailed(r.email) ? 'Invite emailed to' : 'Invite ready for' }}
              <strong>{{ r.member.displayName || r.member.email }}</strong> as
              {{ rowRole(r.member) }}.
            </p>
            <p class="invites__note" data-testid="email-note">{{ emailNote(r.email) }}</p>
            <!--
              When Forge emailed the invite, the copy-and-paste link is only a fallback
              (spam folder, typo), so it starts folded away. Without an email it's the
              only way to reach them, so it stays open.
            -->
            <details class="invites__fallback" [open]="!emailed(r.email)" data-testid="fallback">
              <summary>Send the link yourself instead</summary>
              <label class="invites__field">
                <span>Invite link (works once)</span>
                <div class="invites__copy">
                  <input pInputText readonly [value]="r.inviteLink" (focus)="selectAll($event)" />
                  <p-button
                    [label]="copied() ? 'Copied' : 'Copy link'"
                    [icon]="copied() ? 'pi pi-check' : 'pi pi-copy'"
                    (onClick)="copy(r.inviteLink)"
                    data-testid="copy"
                  />
                </div>
              </label>
              <label class="invites__field">
                <span>Message to paste</span>
                <textarea readonly rows="7" (focus)="selectAll($event)">{{ message(r) }}</textarea>
              </label>
              <p-button
                label="Copy message"
                icon="pi pi-copy"
                severity="secondary"
                (onClick)="copy(message(r))"
              />
            </details>
          </div>
        }
      </div>

      <div class="invites__card">
        <h2>Waiting to accept{{ list()?.isDemo ? ' and demo testers' : '' }}</h2>
        @if (waiting().length === 0) {
          <p class="invites__muted">Nobody is waiting on an invite here.</p>
        } @else {
          <ul class="invites__list">
            @for (row of waiting(); track row.id) {
              <li class="invites__row">
                <div class="invites__who">
                  <strong>{{ row.displayName || row.email }}</strong>
                  <small>{{ row.email }} · {{ rowRole(row) }} · {{ statusLabel(row) }}</small>
                  @if (row.status === 'invited' && row.inviteEmail; as sent) {
                    <small
                      class="invites__email"
                      [class.invites__email--bad]="
                        sent.status !== 'sent' && sent.status !== 'queued'
                      "
                      [title]="sent.error"
                      data-testid="invite-email"
                    >
                      <i
                        class="pi"
                        [class.pi-envelope]="sent.status === 'sent'"
                        [class.pi-clock]="sent.status === 'queued'"
                        [class.pi-exclamation-triangle]="
                          sent.status !== 'sent' && sent.status !== 'queued'
                        "
                        aria-hidden="true"
                      ></i>
                      {{ emailLabel(sent.status) }} {{ sent.at | date: 'MMM d, h:mm a' }}
                    </small>
                  }
                </div>
                <div class="invites__actions">
                  @if (row.status === 'invited') {
                    <p-button
                      label="Resend email"
                      size="small"
                      icon="pi pi-send"
                      [loading]="resending() === row.id"
                      (onClick)="resend(row)"
                      data-testid="resend"
                    />
                    <p-button
                      label="New link"
                      size="small"
                      severity="secondary"
                      icon="pi pi-link"
                      (onClick)="newLink(row)"
                    />
                  }
                  @if (row.status === 'invited' || (row.demoTester && row.status === 'active')) {
                    <p-button
                      [label]="row.status === 'invited' ? 'Cancel invite' : 'End access'"
                      size="small"
                      severity="danger"
                      [text]="true"
                      (onClick)="remove(row)"
                    />
                  }
                </div>
              </li>
            }
          </ul>
        }
      </div>

      @if (list()?.isDemo) {
        <div class="invites__card invites__card--demo" id="reset" data-testid="reset">
          <h2>Reset the demo</h2>
          <p>
            Puts {{ tenantName() }} back to its starting story: clears everything people did
            (progress, quizzes, XP, badges, practicals, live classes, arcade scores), puts the demo
            people back with the passwords on your sign-in sheet, removes people added during demos,
            hides courses built during demos, and writes the history again dated from today. Support
            tickets and logs are kept.
          </p>
          @if (list()?.lastResetAt) {
            <p class="invites__muted">Last reset {{ list()!.lastResetAt | date: 'medium' }}.</p>
          }
          <label class="invites__check">
            <input type="checkbox" name="keepTesters" [(ngModel)]="keepTesters" />
            <span>Keep demo testers’ access (their own progress is still cleared)</span>
          </label>
          <label class="invites__field invites__field--short">
            <span
              >Type <strong>{{ tenantId() }}</strong> to confirm</span
            >
            <input
              pInputText
              name="confirm"
              autocomplete="off"
              autocapitalize="off"
              [(ngModel)]="confirm"
              data-testid="confirm"
            />
          </label>
          <p-button
            label="Reset demo"
            icon="pi pi-refresh"
            severity="danger"
            [loading]="resetting()"
            [disabled]="confirm.trim().toLowerCase() !== tenantId()"
            (onClick)="reset()"
          />
          @if (resetError()) {
            <p class="invites__error" role="alert">{{ resetError() }}</p>
          }
          @if (resetDone(); as done) {
            <p class="invites__success" role="status">
              Demo reset. {{ done.people }} demo people restored{{
                done.passwordsRestored
                  ? ', ' + done.passwordsRestored + ' changed passwords put back'
                  : ''
              }}, {{ done.peopleRemoved + done.peopleDeactivated }} added people removed,
              {{ done.hiddenCourses }} demo-made courses hidden, history rewritten for
              {{ done.enrollmentsWithHistory }} enrollments.
            </p>
          }
        </div>
      }
    </section>
  `,
  styles: [
    `
      .invites {
        max-width: 56rem;
        margin: 2rem auto;
        padding: 0 max(1rem, env(safe-area-inset-left, 0px));
        display: flex;
        flex-direction: column;
        gap: 1.25rem;
      }
      .invites h1 {
        margin: 0;
      }
      .invites h2 {
        margin: 0 0 0.75rem;
        font-size: 1.15rem;
      }
      .invites__lede,
      .invites__muted {
        color: var(--sf-muted, #5b6470);
        margin: 0.25rem 0 0;
      }
      .invites__card {
        background: var(--sf-surface, #fff);
        border: 1px solid var(--sf-line, #e3e6ea);
        border-radius: 0.75rem;
        padding: 1.25rem;
        display: flex;
        flex-direction: column;
        gap: 1rem;
      }
      .invites__fallback summary {
        cursor: pointer;
        color: var(--sf-muted, #5b6470);
        margin-bottom: 0.75rem;
      }
      .invites__fallback[open] {
        display: flex;
        flex-direction: column;
        gap: 1rem;
      }
      .invites__card--demo {
        border-color: #f0c38e;
        background: #fffaf3;
      }
      .invites__card--demo p {
        margin: 0;
      }
      .invites__form {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 1rem;
        align-items: end;
      }
      .invites__roles,
      .invites__check,
      .invites__form p-button {
        grid-column: 1 / -1;
      }
      .invites__field {
        display: flex;
        flex-direction: column;
        gap: 0.35rem;
        min-width: 0;
      }
      .invites__field > span {
        font-weight: 600;
        font-size: 0.9rem;
      }
      .invites__field--short {
        max-width: 18rem;
      }
      .invites__field input,
      .invites__field select,
      .invites__field textarea {
        width: 100%;
        min-height: 2.75rem;
        font: inherit;
        box-sizing: border-box;
      }
      .invites__field select,
      .invites__field textarea {
        border: 1px solid var(--sf-line, #cfd4da);
        border-radius: 0.5rem;
        padding: 0.5rem 0.75rem;
        background: #fff;
      }
      .invites__roles {
        border: 0;
        padding: 0;
        margin: 0;
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr));
        gap: 0.6rem;
      }
      .invites__roles legend {
        font-weight: 600;
        font-size: 0.9rem;
        margin-bottom: 0.35rem;
      }
      .invites__role {
        display: flex;
        gap: 0.6rem;
        align-items: flex-start;
        border: 1px solid var(--sf-line, #e3e6ea);
        border-radius: 0.6rem;
        padding: 0.7rem 0.8rem;
        cursor: pointer;
        min-height: 2.75rem;
      }
      .invites__role--on {
        border-color: var(--sf-orange, #e8730c);
        box-shadow: 0 0 0 1px var(--sf-orange, #e8730c);
      }
      .invites__role input {
        margin-top: 0.2rem;
      }
      .invites__role span,
      .invites__check span {
        display: flex;
        flex-direction: column;
        gap: 0.15rem;
      }
      .invites__role small,
      .invites__check small,
      .invites__who small {
        color: var(--sf-muted, #5b6470);
        line-height: 1.35;
      }
      .invites__check {
        display: flex;
        gap: 0.6rem;
        align-items: flex-start;
        min-height: 2.75rem;
      }
      .invites__check input {
        margin-top: 0.25rem;
        width: 1.1rem;
        height: 1.1rem;
      }
      .invites__error {
        color: #b00020;
        margin: 0;
      }
      .invites__success {
        color: #1d6b3a;
        margin: 0;
      }
      .invites__result {
        border-top: 1px solid var(--sf-line, #e3e6ea);
        padding-top: 1rem;
        display: flex;
        flex-direction: column;
        gap: 0.75rem;
      }
      .invites__result-head {
        margin: 0;
        display: flex;
        gap: 0.4rem;
        align-items: baseline;
        flex-wrap: wrap;
      }
      .invites__result-head .pi {
        color: #1d6b3a;
      }
      .invites__note {
        margin: 0;
        padding: 0.6rem 0.8rem;
        border-radius: 0.5rem;
        background: #f3f6fa;
      }
      .invites__copy {
        display: flex;
        gap: 0.5rem;
      }
      .invites__copy input {
        flex: 1 1 auto;
        min-width: 0;
      }
      .invites__copy p-button ::ng-deep .p-button {
        white-space: nowrap;
        height: 100%;
      }
      .invites__list {
        list-style: none;
        margin: 0;
        padding: 0;
        display: flex;
        flex-direction: column;
      }
      .invites__row {
        display: flex;
        justify-content: space-between;
        gap: 0.75rem;
        padding: 0.7rem 0;
        border-top: 1px solid var(--sf-line, #eef0f2);
        flex-wrap: wrap;
      }
      .invites__who {
        display: flex;
        flex-direction: column;
        min-width: 0;
        overflow-wrap: anywhere;
      }
      .invites__email {
        display: inline-flex;
        gap: 0.35rem;
        align-items: center;
        color: #1d6b3a !important;
      }
      .invites__email--bad {
        color: #b00020 !important;
      }
      .invites__actions {
        display: flex;
        gap: 0.4rem;
        align-items: center;
        flex-wrap: wrap;
      }
      /* Phones and iPhone Duo folded: one column, full-width buttons. */
      @media (max-width: 40rem) {
        .invites {
          margin-top: 1rem;
        }
        .invites__card {
          padding: 1rem;
        }
        .invites__form {
          grid-template-columns: 1fr;
        }
        .invites__field--short {
          max-width: none;
        }
        .invites__copy {
          flex-direction: column;
        }
        .invites__form p-button ::ng-deep .p-button,
        .invites__card--demo p-button ::ng-deep .p-button {
          width: 100%;
          justify-content: center;
        }
      }
    `,
  ],
})
export class InvitesComponent implements OnInit {
  private readonly api = inject(InvitesService);
  private readonly tenantsApi = inject(TenantsService);
  private readonly route = inject(ActivatedRoute);
  @ViewChild('form') private readonly form?: NgForm;

  protected readonly dayOptions = [3, 7, 14, 30];
  protected readonly tenants = signal<TenantRow[]>([]);
  protected readonly tenantId = signal('');
  protected readonly list = signal<InviteList | null>(null);
  protected readonly result = signal<InviteLink | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly busy = signal(false);
  protected readonly copied = signal(false);
  protected readonly resetting = signal(false);
  protected readonly resetDone = signal<DemoResetResult | null>(null);
  protected readonly resetError = signal<string | null>(null);
  /** The row whose "Resend email" is on its way. */
  protected readonly resending = signal<string | null>(null);

  protected readonly roles = computed(
    () => this.list()?.roles ?? (['tenant_admin', 'instructor', 'learner'] as InviteRole[]),
  );
  protected readonly waiting = computed(() => this.list()?.invites ?? []);
  protected readonly tenantName = computed(
    () => this.tenants().find((t) => t.id === this.tenantId())?.name ?? this.tenantId(),
  );

  protected email = '';
  protected displayName = '';
  protected role: InviteRole = 'learner';
  protected accessDays = 14;
  protected sendEmail = true;
  protected emailLanguage: '' | 'en' | 'es' = '';
  protected keepTesters = true;
  protected confirm = '';

  async ngOnInit(): Promise<void> {
    try {
      const rows = (await this.tenantsApi.list()).filter((t) => t.status !== 'archived');
      this.tenants.set(rows);
      const wanted = this.route.snapshot.queryParamMap.get('tenant');
      const first = rows.find((t) => t.id === wanted) ?? rows[0];
      if (first) await this.pickTenant(first.id);
      if (this.route.snapshot.fragment === 'reset') {
        // From the Tenants page's "Reset demo" button.
        setTimeout(() => document.getElementById('reset')?.scrollIntoView({ behavior: 'smooth' }));
      }
    } catch (err) {
      this.error.set(apiErrorMessage(err, 'Couldn’t load organizations'));
    }
  }

  protected label(role: string): string {
    return ROLE_LABELS[role] ?? role;
  }

  protected hint(role: string): string {
    return ROLE_HINTS[role] ?? '';
  }

  protected rowRole(row: InviteRow): string {
    return row.demoTester ? ROLE_LABELS['demo_tester'] : this.label(row.role);
  }

  protected statusLabel(row: InviteRow): string {
    if (row.status === 'invited') return 'hasn’t accepted yet';
    if (row.status === 'deactivated') return 'access ended';
    if (row.accessExpiresAt) {
      return `access until ${new Date(row.accessExpiresAt).toLocaleDateString()}`;
    }
    return 'active';
  }

  protected emailNote(outcome: string): string {
    return EMAIL_NOTES[outcome] ?? '';
  }

  /** Whether Forge took care of emailing the invite (sent now, or queued to retry). */
  protected emailed(outcome: string): boolean {
    return outcome === 'sent' || outcome === 'queued';
  }

  protected emailLabel(status: string): string {
    return INVITE_EMAIL_LABELS[status] ?? status;
  }

  protected message(r: InviteLink): string {
    const org = this.tenantName();
    const name = r.member.displayName ? `Hi ${r.member.displayName.split(' ')[0]},` : 'Hi,';
    const tester = r.member.demoTester ? ' It’s our demo company, so try anything you like.' : '';
    return (
      `${name}\n\nYou're invited to ${org} on Soteria Forge.${tester} ` +
      `Open this link to set your password (it works once):\n${r.inviteLink}\n\n` +
      `After that, sign in at ${r.signInUrl}`
    );
  }

  protected async pickTenant(id: string): Promise<void> {
    this.tenantId.set(id);
    this.result.set(null);
    this.resetDone.set(null);
    this.confirm = '';
    this.error.set(null);
    await this.refresh();
    if (!this.roles().includes(this.role)) this.role = 'learner';
  }

  private async refresh(): Promise<void> {
    try {
      this.list.set(await this.api.list(this.tenantId()));
    } catch (err) {
      this.list.set(null);
      this.error.set(apiErrorMessage(err, 'Couldn’t load invites'));
    }
  }

  protected async send(): Promise<void> {
    this.busy.set(true);
    this.error.set(null);
    this.result.set(null);
    this.copied.set(false);
    try {
      const result = await this.api.invite(this.tenantId(), {
        email: this.email.trim(),
        displayName: this.displayName.trim() || undefined,
        role: this.role,
        sendEmail: this.sendEmail,
        accessDays: this.role === 'demo_tester' ? this.accessDays : undefined,
        emailLanguage: this.emailLanguage,
      });
      this.result.set(result);
      this.form?.resetForm({
        role: this.role,
        sendEmail: this.sendEmail,
        days: this.accessDays,
        emailLanguage: this.emailLanguage,
      });
      this.email = '';
      this.displayName = '';
      await this.refresh();
    } catch (err) {
      this.error.set(apiErrorMessage(err, 'Couldn’t create the invite'));
    } finally {
      this.busy.set(false);
    }
  }

  protected async newLink(row: InviteRow): Promise<void> {
    this.error.set(null);
    this.copied.set(false);
    try {
      this.result.set(await this.api.newLink(this.tenantId(), row.id));
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (err) {
      this.error.set(apiErrorMessage(err, 'Couldn’t make a new link'));
    }
  }

  /** Email them a fresh link (the old one stops working) and show it to copy too. */
  protected async resend(row: InviteRow): Promise<void> {
    this.error.set(null);
    this.copied.set(false);
    this.resending.set(row.id);
    try {
      this.result.set(await this.api.newLink(this.tenantId(), row.id, true));
      await this.refresh();
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (err) {
      this.error.set(apiErrorMessage(err, 'Couldn’t resend the invite'));
    } finally {
      this.resending.set(null);
    }
  }

  protected async remove(row: InviteRow): Promise<void> {
    const what = row.status === 'invited' ? 'Cancel this invite' : 'End this demo tester’s access';
    if (!window.confirm(`${what} for ${row.email}?`)) return;
    this.error.set(null);
    try {
      await this.api.remove(this.tenantId(), row.id);
      if (this.result()?.member.id === row.id) this.result.set(null);
      await this.refresh();
    } catch (err) {
      this.error.set(apiErrorMessage(err, 'Couldn’t change that invite'));
    }
  }

  protected async reset(): Promise<void> {
    this.resetting.set(true);
    this.resetError.set(null);
    this.resetDone.set(null);
    try {
      this.resetDone.set(await this.api.resetDemo(this.tenantId(), this.confirm, this.keepTesters));
      this.confirm = '';
      await this.refresh();
    } catch (err) {
      this.resetError.set(apiErrorMessage(err, 'The reset didn’t finish; nothing was changed'));
    } finally {
      this.resetting.set(false);
    }
  }

  protected async copy(text: string): Promise<void> {
    try {
      await navigator.clipboard.writeText(text);
      this.copied.set(true);
      setTimeout(() => this.copied.set(false), 2500);
    } catch {
      this.error.set('Your browser blocked copying: tap the link box and copy it by hand.');
    }
  }

  protected selectAll(event: Event): void {
    (event.target as HTMLInputElement | HTMLTextAreaElement).select();
  }
}
