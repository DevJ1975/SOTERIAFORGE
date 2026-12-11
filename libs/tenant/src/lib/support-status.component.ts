import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import type { TicketStatus } from './support-api';

/** A ticket status as a coloured pill ("Waiting on you" stands out). */
@Component({
  selector: 'assurance-ticket-status',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<span class="tstatus" [attr.data-status]="status()">{{ label() }}</span>`,
  styles: [
    `
      .tstatus {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: var(--sf-text-xs, 0.75rem);
        font-weight: var(--sf-weight-semibold, 600);
        white-space: nowrap;
        background: var(--sf-muted-bg, #eee);
        color: var(--sf-ink, #222);
      }
      [data-status='open'] {
        background: #e6efff;
        color: #1d4ed8;
      }
      [data-status='in_progress'] {
        background: #fff4d6;
        color: #8a5a00;
      }
      [data-status='waiting'] {
        background: var(--sf-ember-soft, #fde4da);
        color: var(--sf-ember-on-soft, #a3330f);
      }
      [data-status='resolved'] {
        background: var(--sf-success-soft, #e2f5e9);
        color: var(--sf-success-ink, #1b6b3a);
      }
    `,
  ],
})
export class TicketStatusComponent {
  readonly status = input.required<TicketStatus>();
  readonly label = input.required<string>();
}
