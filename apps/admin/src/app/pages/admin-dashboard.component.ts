import { ChangeDetectionStrategy, Component, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { CardModule } from 'primeng/card';

interface AdminSection {
  title: string;
  description: string;
  link?: string;
}

@Component({
  selector: 'assurance-admin-dashboard',
  standalone: true,
  imports: [CardModule, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="admin-dash">
      <h1>Admin Console</h1>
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
  protected readonly sections = signal<AdminSection[]>([
    {
      title: 'Members',
      description: 'Manage tenant members, roles, and invitations (Phase 1+).',
      link: '/members',
    },
    {
      title: 'Courses',
      description: 'Create and assign courses to learners (Phase 1+).',
      link: '/courses',
    },
    {
      title: 'Branding',
      description: 'Customize tenant colours, logos, and domain (Phase 1+).',
      link: '/branding',
    },
    {
      title: 'Quizzes',
      description: 'Build and manage quizzes for courses (Phase 4).',
      link: '/quizzes',
    },
    {
      title: 'Games',
      description: 'Create and configure no-code card games for courses (Phase 5).',
      link: '/games',
    },
    {
      title: 'Practical evaluations',
      description:
        'Record the workplace forklift evaluation on a real truck, from a phone. Your organization certifies; Forge keeps the record.',
      link: '/practical',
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
      description: 'Upload documents for AI-powered Q&A (Phase 1+).',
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
      title: 'SCORM and xAPI',
      description:
        'Import SCORM packages, export courses for another LMS, and monitor LRS delivery.',
      link: '/standards',
    },
    {
      title: 'Reports',
      description: 'Export completion, compliance, and usage reports (Phase 1+).',
      link: '/reports',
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
