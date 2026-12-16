import { ChangeDetectionStrategy, Component, computed, input, signal } from '@angular/core';
import { SfBadgeComponent, type SfBadgeState } from '@assurance/ui';
import type { MissionBadge } from './home.models';

/** Home › Mission badges: earned / credential / in progress / locked, with words. */
@Component({
  selector: 'assurance-home-badges-card',
  standalone: true,
  imports: [SfBadgeComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { class: 'sf-card hb' },
  template: `
    <div class="hb__head">
      <h2 class="sf-h3" id="hb-h">Mission badges</h2>
      <span class="sf-sub hb__count">{{ earnedCount() }} of {{ badges().length }} earned</span>
    </div>
    <ul class="hb__grid" aria-labelledby="hb-h">
      @for (b of visible(); track b.badge.id) {
        <li><sf-badge [name]="b.badge.name" [icon]="b.badge.icon" [state]="b.state" /></li>
      }
    </ul>
    @if (badges().length > maxVisible()) {
      <button
        type="button"
        class="sf-btn sf-btn--ghost hb__more"
        [attr.aria-expanded]="expanded()"
        (click)="expanded.set(!expanded())"
      >
        {{ expanded() ? 'Show fewer' : 'Show all ' + badges().length + ' badges' }}
      </button>
    }
  `,
  styles: [
    `
      :host {
        display: block;
      }
      .hb__head {
        display: flex;
        align-items: baseline;
        gap: var(--sf-space-2);
      }
      .hb__count {
        margin-left: auto;
        font-size: 14px;
      }
      .hb__grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(96px, 1fr));
        gap: var(--sf-space-4) var(--sf-space-2);
        margin: 18px 0 0;
        padding: 0;
        list-style: none;
      }
      .hb__grid li {
        display: flex;
        justify-content: center;
      }
      .hb__grid sf-badge {
        width: 100%;
      }
      .hb__more {
        display: block;
        margin: var(--sf-space-4) auto 0;
        min-height: 44px;
      }
      @media (max-width: 30rem) {
        .hb__grid {
          grid-template-columns: repeat(3, minmax(0, 1fr));
        }
      }
    `,
  ],
})
export class HomeBadgesCardComponent {
  readonly badges = input.required<readonly { badge: MissionBadge; state: SfBadgeState }[]>();
  /** How many medallions to show; the count still covers the whole catalog. */
  readonly maxVisible = input<number>(6);

  protected readonly expanded = signal(false);

  /** Earned and credentials first, then in progress, then locked; catalog order within. */
  protected readonly ordered = computed(() => {
    const rank: Record<SfBadgeState, number> = { credential: 0, earned: 0, progress: 1, locked: 2 };
    return this.badges()
      .map((b, i) => ({ b, i }))
      .sort((x, y) => (rank[x.b.state] ?? 2) - (rank[y.b.state] ?? 2) || x.i - y.i)
      .map(({ b }) => b);
  });
  protected readonly visible = computed(() =>
    this.expanded() ? this.ordered() : this.ordered().slice(0, this.maxVisible()),
  );
  protected readonly earnedCount = computed(
    () => this.badges().filter((b) => b.state === 'earned' || b.state === 'credential').length,
  );
}
