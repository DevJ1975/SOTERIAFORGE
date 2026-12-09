import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TenantService } from '@assurance/auth';
import { ACADEMY_TENANT_ID, ProgramsApi, type SeatInviteSummary } from '@assurance/lms-core';

const day = new Intl.DateTimeFormat('en-US', { dateStyle: 'medium', timeZone: 'UTC' });

/**
 * Seat invites: a company that registered for an academy class wants to give this
 * learner one of its seats. The learner is only seated (and enrolled in the class's
 * courses) once they accept here. Academy tenant only; renders nothing when there is
 * nothing to answer, so employer tenants and most learners never see it.
 */
@Component({
  selector: 'assurance-seat-invites-card',
  standalone: true,
  imports: [RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (invites().length || notice() || error()) {
      <section class="sf-card si" aria-labelledby="si-title">
        <h2 class="sf-h3" id="si-title">Class invites</h2>
        @if (notice(); as n) {
          <p class="si__notice" role="status">
            {{ n }}
            @if (accepted()) {
              <a routerLink="/courses">Go to Courses</a>
            }
          </p>
        }
        @if (error()) {
          <p class="si__error" role="alert">{{ error() }}</p>
        }
        <ul class="si__list">
          @for (inv of invites(); track inv.id) {
            <li class="si__item">
              <div class="si__what">
                <strong>{{ inv.companyName }}</strong> wants to give you a seat in
                <strong>{{ inv.offering.program.title }}</strong>
                <span class="sf-sub si__when"
                  >{{ inv.offering.name }} · starts {{ date(inv.offering.startsOn) }}</span
                >
              </div>
              <div class="si__actions">
                <button
                  type="button"
                  class="sf-btn sf-btn--primary"
                  [disabled]="busy() === inv.id"
                  (click)="answer(inv, true)"
                  [attr.aria-label]="'Accept the seat in ' + inv.offering.program.title"
                >
                  Accept
                </button>
                <button
                  type="button"
                  class="sf-btn"
                  [disabled]="busy() === inv.id"
                  (click)="answer(inv, false)"
                  [attr.aria-label]="'Decline the seat in ' + inv.offering.program.title"
                >
                  Decline
                </button>
              </div>
            </li>
          }
        </ul>
      </section>
    }
  `,
  styles: [
    `
      :host {
        display: block;
      }
      .si__list {
        display: grid;
        gap: var(--sf-space-3);
        margin: var(--sf-space-3) 0 0;
        padding: 0;
        list-style: none;
      }
      .si__item {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: var(--sf-space-3);
        padding-top: var(--sf-space-3);
        border-top: 1px solid var(--sf-line);
      }
      .si__item:first-child {
        border-top: 0;
        padding-top: 0;
      }
      .si__when {
        display: block;
        margin-top: var(--sf-space-1);
      }
      .si__actions {
        display: flex;
        gap: var(--sf-space-2);
      }
      .si__actions .sf-btn {
        min-height: 44px;
      }
      .si__notice {
        margin: var(--sf-space-2) 0 0;
        font-weight: var(--sf-weight-semibold);
      }
      .si__error {
        margin: var(--sf-space-2) 0 0;
        color: var(--sf-danger-ink, #b42318);
      }
    `,
  ],
})
export class SeatInvitesCardComponent implements OnInit {
  private readonly api = inject(ProgramsApi);
  private readonly tenant = inject(TenantService);

  protected readonly invites = signal<SeatInviteSummary[]>([]);
  protected readonly busy = signal<string | null>(null);
  protected readonly notice = signal('');
  protected readonly accepted = signal(false);
  protected readonly error = signal('');

  ngOnInit(): void {
    if (this.tenant.tenantId() !== ACADEMY_TENANT_ID) return;
    void this.load();
  }

  protected date(iso: string): string {
    return day.format(new Date(`${iso}T00:00:00Z`));
  }

  protected async answer(invite: SeatInviteSummary, accept: boolean): Promise<void> {
    this.busy.set(invite.id);
    this.error.set('');
    try {
      await this.api.answerInvite(invite.id, accept);
      this.accepted.set(accept);
      this.notice.set(
        accept
          ? `You're in ${invite.offering.program.title}. Its courses are now in your list.`
          : `You declined the seat in ${invite.offering.program.title}.`,
      );
      this.invites.update((list) => list.filter((i) => i.id !== invite.id));
    } catch (err: unknown) {
      this.error.set(messageOf(err) ?? 'That did not go through. Please try again.');
      await this.load();
    } finally {
      this.busy.set(null);
    }
  }

  private async load(): Promise<void> {
    try {
      this.invites.set((await this.api.mine()).invites ?? []);
    } catch {
      // Not an academy member, or offline: the card simply stays hidden.
      this.invites.set([]);
    }
  }
}

/** The API's own message for a refused answer (e.g. "This registration was cancelled."). */
function messageOf(err: unknown): string | null {
  const body = (err as { error?: unknown })?.error;
  if (typeof body === 'string' && body) return body;
  if (body && typeof body === 'object') {
    const detail = (body as { detail?: unknown }).detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(body) && typeof body[0] === 'string') return body[0];
  }
  return null;
}
