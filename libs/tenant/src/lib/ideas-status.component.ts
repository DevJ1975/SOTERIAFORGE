import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import type { IdeaStatus } from './ideas-api';

/** An idea's status as a coloured pill. Planned and Done stand out: that's the good news. */
@Component({
  selector: 'assurance-idea-status',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<span class="istatus" [attr.data-status]="status()">{{ label() }}</span>`,
  styles: [
    `
      .istatus {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: var(--sf-text-xs, 0.75rem);
        font-weight: var(--sf-weight-semibold, 600);
        white-space: nowrap;
        background: var(--sf-muted-bg, #eee);
        color: var(--sf-ink, #222);
      }
      [data-status='new'] {
        background: #e6efff;
        color: #1d4ed8;
      }
      [data-status='under_review'] {
        background: #fff4d6;
        color: #8a5a00;
      }
      [data-status='planned'] {
        background: var(--sf-ember-soft, #fde4da);
        color: var(--sf-ember-on-soft, #a3330f);
      }
      [data-status='done'] {
        background: var(--sf-success-soft, #e2f5e9);
        color: var(--sf-success-ink, #1b6b3a);
      }
    `,
  ],
})
export class IdeaStatusComponent {
  readonly status = input.required<IdeaStatus>();
  readonly label = input.required<string>();
}
