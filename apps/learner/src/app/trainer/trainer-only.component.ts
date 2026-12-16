import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { Router } from '@angular/router';
import { ASSURANCE_ENV, AuthService, TenantService } from '@assurance/auth';
import { SfIconComponent } from '@assurance/ui';
import { TranslocoModule } from '@jsverse/transloco';

/**
 * Shown on trainer.<root> to someone signed in whose role can't run a live class
 * (a learner, or a company admin). Rather than a bare "access denied", it sends them
 * where they belong: their own company's Forge site, which is where learners join
 * live classes too.
 */
@Component({
  selector: 'assurance-trainer-only',
  standalone: true,
  imports: [TranslocoModule, SfIconComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <main class="only" *transloco="let t; read: 'trainer'">
      <div class="hero" aria-hidden="true"><sf-icon name="lock" size="lg" /></div>
      <h1>{{ t('onlyTitle') }}</h1>
      <p>{{ t('onlyBody') }}</p>
      @if (companyUrl(); as url) {
        <a class="primary" [href]="url"><sf-icon name="arrow-right" /> {{ t('goToCompany') }}</a>
      }
      <p class="admin">{{ t('onlyAdminNote') }}</p>
      <div class="actions">
        <button type="button" (click)="switchAccount()">{{ t('switchAccount') }}</button>
        <button type="button" (click)="switchCompany()">{{ t('switchCompany') }}</button>
      </div>
    </main>
  `,
  styles: [
    `
      .only {
        max-width: 30rem;
        margin: 0 auto;
        padding: 3rem 1rem;
        text-align: center;
        display: grid;
        gap: 1rem;
      }
      /* sf-icon draws at a fixed size; scale the hero up so the page leads with it. */
      .hero {
        display: flex;
        justify-content: center;
        padding: 1.75rem 0 1rem;
      }
      .hero sf-icon {
        display: inline-block;
        transform: scale(2.5);
      }
      .primary,
      button {
        min-height: 48px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        gap: 0.5rem;
        font-weight: 700;
      }
      .admin {
        font-size: 0.9rem;
      }
      .actions {
        display: grid;
        gap: 0.5rem;
      }
    `,
  ],
})
export class TrainerOnlyComponent {
  private readonly auth = inject(AuthService);
  private readonly tenant = inject(TenantService);
  private readonly router = inject(Router);
  private readonly env = inject(ASSURANCE_ENV);

  /** Their company's own Forge site, where learners sign in and join classes. */
  protected readonly companyUrl = computed(() => {
    const id = this.tenant.tenantId();
    return id ? `https://${id}.${this.env.rootDomain}/engage` : null;
  });

  protected async switchAccount(): Promise<void> {
    await this.auth.signOutUser();
    await this.router.navigate(['/login'], { queryParams: { returnUrl: '/engage' } });
  }

  protected async switchCompany(): Promise<void> {
    await this.auth.signOutUser();
    this.tenant.chooseCompany(null);
    await this.router.navigate(['/trainer/company']);
  }
}
