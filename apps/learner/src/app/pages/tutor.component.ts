import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { AuthService, TenantService } from '@assurance/auth';
import { TutorChatComponent } from '@assurance/ai-tutor';

@Component({
  selector: 'assurance-learner-tutor',
  standalone: true,
  imports: [RouterLink, TutorChatComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="tutor-page" aria-labelledby="tutor-heading">
      <nav class="tutor-page__nav" aria-label="Page navigation">
        <a routerLink="/">← Back to Dashboard</a>
      </nav>

      <h1 id="tutor-heading" class="tutor-page__title">Otis, your AI Tutor</h1>

      @if (tenantId() && uid()) {
        <div class="tutor-page__chat">
          <assurance-tutor-chat [tenantId]="tenantId()!" [uid]="uid()!" />
        </div>
      } @else {
        <p class="tutor-page__unavailable">Tutor unavailable — session not fully resolved.</p>
      }
    </section>
  `,
  styles: [
    `
      .tutor-page {
        max-width: 60rem;
        margin: 0 auto;
        display: flex;
        flex-direction: column;
        /* dvh tracks the dynamic viewport so iOS browser chrome / the keyboard
           doesn't clip the chat (MO-03). Take off the top bar, the phone tab bar and the
           shell's padding so the question box is never hidden behind the tab bar
           (iPhone Duo folded). Short screens scroll instead of squashing the chat. */
        height: calc(
          100dvh - var(--sf-topbar-height, 64px) - var(--sf-shell-bottom-inset, 0px) - 2 *
            var(--sf-gutter, 1rem)
        );
        min-height: 26rem;
      }
      .tutor-page__nav {
        margin-bottom: 0.5rem;
      }
      .tutor-page__nav a {
        display: inline-flex;
        align-items: center;
        min-height: 44px;
        color: var(--assurance-primary, #0b5fff);
        text-decoration: none;
      }
      .tutor-page__title {
        margin: 0 0 1rem;
        font-size: clamp(1.5rem, 4vw, 2rem);
      }
      .tutor-page__chat {
        flex: 1;
        border: 1px solid var(--surface-200, #e5e7eb);
        border-radius: 0.75rem;
        overflow: hidden;
        min-height: 0;
      }
      .tutor-page__unavailable {
        color: var(--assurance-text-muted, #666);
      }
    `,
  ],
})
export class TutorPageComponent {
  private readonly auth = inject(AuthService);
  private readonly tenantSvc = inject(TenantService);

  protected readonly tenantId = computed(() => this.tenantSvc.tenantId() ?? null);
  protected readonly uid = computed(() => this.auth.principal()?.uid ?? null);
}
