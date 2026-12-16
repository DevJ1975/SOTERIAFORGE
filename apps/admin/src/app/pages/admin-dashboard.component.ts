import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { AuthService, formatTenantId } from '@assurance/auth';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';

interface AdminSection {
  title: string;
  description: string;
  link?: string;
}

@Component({
  selector: 'assurance-admin-dashboard',
  standalone: true,
  imports: [ButtonModule, CardModule, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="admin-dash">
      <h1>Admin Console</h1>
      @if (tenantId(); as id) {
        <div class="admin-dash__tenant-id" data-testid="tenant-id">
          <div>
            <p class="admin-dash__tenant-id-label">Your Tenant ID</p>
            <p class="admin-dash__tenant-id-number">{{ id }}</p>
            <p class="admin-dash__tenant-id-help">
              Course builders type this number to connect the Soteria Forge desktop app to
              {{ tenantName() }}. It is not a password: they still sign in with their own account.
            </p>
          </div>
          <p-button
            [label]="copied() ? 'Copied' : 'Copy'"
            [icon]="copied() ? 'pi pi-check' : 'pi pi-copy'"
            severity="secondary"
            [attr.aria-label]="'Copy Tenant ID ' + id"
            (onClick)="copy()"
          />
          <span class="admin-dash__sr-only" aria-live="polite">{{
            copied() ? 'Tenant ID copied' : ''
          }}</span>
        </div>
      }
      <div class="admin-dash__grid">
        @for (section of sections(); track section.title) {
          @if (section.link) {
            <a [routerLink]="section.link" class="admin-dash__tile-link">
              <p-card [header]="section.title">
                <p>{{ section.description }}</p>
              </p-card>
            </a>
          } @else {
            <p-card [header]="section.title">
              <p>{{ section.description }}</p>
            </p-card>
          }
        }
      </div>
    </section>
  `,
  styles: [
    `
      .admin-dash {
        max-width: 72rem;
        margin: 2rem auto;
        padding: 0 1rem;
      }
      .admin-dash__tenant-id {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 1rem;
        margin-top: 1rem;
        padding: 1rem 1.25rem;
        border: 1px solid var(--p-content-border-color, #e6e1d8);
        border-radius: 0.75rem;
      }
      .admin-dash__tenant-id p {
        margin: 0;
      }
      .admin-dash__tenant-id-label {
        font-weight: 600;
      }
      .admin-dash__tenant-id-number {
        font-size: 2rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        font-variant-numeric: tabular-nums;
      }
      .admin-dash__tenant-id-help {
        max-width: 40rem;
      }
      .admin-dash__sr-only {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip: rect(0 0 0 0);
        white-space: nowrap;
      }
      .admin-dash__grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(18rem, 1fr));
        gap: 1.25rem;
        margin-top: 1.5rem;
      }
      .admin-dash__tile-link {
        text-decoration: none;
        color: inherit;
        display: block;
      }
      .admin-dash__tile-link:hover {
        opacity: 0.85;
      }
    `,
  ],
})
export class AdminDashboardComponent {
  private readonly auth = inject(AuthService);
  /** "482 917", or '' when the acting tenant has none (the library). */
  protected readonly tenantId = computed(() =>
    formatTenantId(this.auth.me()?.tenant?.identityNumber),
  );
  protected readonly tenantName = computed(
    () => this.auth.me()?.tenant?.name ?? 'your organization',
  );
  protected readonly copied = signal(false);

  protected async copy(): Promise<void> {
    const number = this.auth.me()?.tenant?.identityNumber;
    if (!number) return;
    try {
      await navigator.clipboard.writeText(number);
      this.copied.set(true);
      setTimeout(() => this.copied.set(false), 2000);
    } catch {
      this.copied.set(false);
    }
  }

  protected readonly sections = signal<AdminSection[]>([
    {
      title: 'Wiki & FAQ',
      description:
        'Step-by-step guides with pictures for every page here, and answers to common questions. English and Spanish.',
      link: '/wiki',
    },
    {
      title: 'Members',
      description: 'Manage tenant members, roles, and invitations.',
      link: '/members',
    },
    {
      title: 'Announcements',
      description:
        'Message your people. It shows in the Forge app and can pop up as a notification on their phone or iPad.',
      link: '/announcements',
    },
    {
      title: 'Courses',
      description: 'Create and assign courses to learners.',
      link: '/courses',
    },
    {
      title: 'Branding',
      description: 'Customize tenant colours, logos, and domain.',
      link: '/branding',
    },
    {
      title: 'Quizzes',
      description: 'Build and manage quizzes for courses.',
      link: '/quizzes',
    },
    {
      title: 'Games',
      description: 'Create and configure no-code card games for courses.',
      link: '/games',
    },
    {
      title: 'Practical evaluations',
      description:
        'Record the workplace forklift evaluation on a real truck, from a phone. Your organization certifies; Forge keeps the record.',
      link: '/practical',
    },
    {
      title: 'Floor checks',
      description:
        'Sign off the on-the-job check that ends a course (HazCom and others). Tick each item you saw, from a phone.',
      link: '/floor-checks',
    },
    {
      title: 'Training matrix',
      description:
        'Positions and the courses each requires. New hires get their training automatically, with due reminders.',
      link: '/training-matrix',
    },
    {
      title: 'Cohorts & crews',
      description: 'Organize learners into cohorts, sections and crews for the crew board.',
      link: '/cohorts',
    },
    {
      title: 'Badges',
      description: 'Define mission badges and credentials, and sign off credentials.',
      link: '/badges',
    },
    {
      title: 'Arcade',
      description: 'Choose whether your organization joins the cross-tenant arcade boards.',
      link: '/arcade',
    },
    {
      title: 'AI Knowledge Base',
      description: 'Upload documents for AI-powered Q&A.',
      link: '/knowledge',
    },
    {
      title: 'Coach review',
      description: 'Check Ask Forge answers learners marked unhelpful or that went unanswered.',
      link: '/coach-review',
    },
    {
      title: 'Analytics',
      description: 'See progress and weekly activity, and which learners may need a check-in.',
      link: '/analytics',
    },
    {
      title: 'Compliance & competency report',
      description:
        'Where your people stand on required training and how well they perform, as PDF or PowerPoint.',
      link: '/client-report',
    },
    {
      title: 'SCORM and xAPI',
      description:
        'Import SCORM packages, export courses for another LMS, and monitor LRS delivery.',
      link: '/standards',
    },
    {
      title: 'Send records to your LMS (xAPI)',
      description:
        "Connect your company's Learning Record Store and Forge sends starts, completions, quiz scores and simulator results to it.",
      link: '/lrs',
    },
    {
      title: 'Reports',
      description: 'Export completion, compliance, and usage reports.',
      link: '/reports',
    },
    {
      title: 'Support tickets',
      description:
        'Answer questions and problems your learners send from their portal, and track each ticket to done.',
      link: '/support',
    },
    {
      title: 'Ideas board',
      description:
        'Ideas your people post to make work safer and better: answer them, set a status, join duplicates.',
      link: '/ideas',
    },
    {
      title: 'Error log',
      description:
        'See every error your people ran into in Forge (server problems and app crashes), newest first.',
      link: '/errors',
    },
    {
      title: 'Audit log',
      description: 'Review sign-ins, role changes and other sensitive actions, and export them.',
      link: '/audit',
    },
    {
      title: 'Access review',
      description: 'Check who holds staff and admin rights each quarter, and sign it off.',
      link: '/access-review',
    },
    {
      title: 'Security',
      description: 'Two-step sign-in and your active sessions.',
      link: '/security',
    },
  ]);
}
