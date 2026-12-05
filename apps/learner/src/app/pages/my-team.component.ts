import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  PLATFORM_ID,
  inject,
  signal,
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import {
  type TeamReport,
  TeamReportComponent,
  WorkforceService,
  adminErrorMessage,
} from '@assurance/tenant';

/**
 * A supervisor's team: the required training each direct report still has to do,
 * ready to print. Linked from supervisors' reminder emails.
 */
@Component({
  selector: 'assurance-my-team',
  standalone: true,
  imports: [TeamReportComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="my-team">
      <div class="my-team__bar">
        <h1>My team's training</h1>
        @if (report()?.members?.length) {
          <button type="button" class="my-team__print" (click)="print()">Print list</button>
        }
      </div>
      @if (loading()) {
        <p>Loading…</p>
      } @else if (error()) {
        <p class="my-team__error" role="alert">{{ error() }}</p>
      } @else if (report(); as r) {
        @if (r.members.length === 0) {
          <p>Nobody reporting to you has training to do right now.</p>
        } @else {
          <assurance-team-report [report]="r" />
        }
      }
    </section>
  `,
  styles: [
    `
      .my-team {
        max-width: 60rem;
        margin: 1.5rem auto;
        padding: 0 1rem;
      }
      .my-team__bar {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 1rem;
      }
      .my-team__print {
        padding: 0.5rem 1rem;
        border-radius: 0.375rem;
        border: 1px solid currentColor;
        background: none;
        cursor: pointer;
        font: inherit;
      }
      .my-team__error {
        color: #b00020;
      }
    `,
  ],
})
export class MyTeamComponent implements OnInit {
  private readonly api = inject(WorkforceService);
  private readonly platformId = inject(PLATFORM_ID);

  protected readonly report = signal<TeamReport | null>(null);
  protected readonly loading = signal(true);
  protected readonly error = signal<string | null>(null);

  async ngOnInit(): Promise<void> {
    try {
      this.report.set(await this.api.myTeam());
    } catch (err) {
      this.error.set(adminErrorMessage(err, "Couldn't load your team."));
    } finally {
      this.loading.set(false);
    }
  }

  protected print(): void {
    if (isPlatformBrowser(this.platformId)) window.print();
  }
}
