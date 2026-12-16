import { ChangeDetectionStrategy, Component } from '@angular/core';
import { RouterLink } from '@angular/router';
import { CardModule } from 'primeng/card';

interface PlatformSection {
  title: string;
  description: string;
  link?: string;
}

@Component({
  selector: 'assurance-superadmin-dashboard',
  standalone: true,
  imports: [CardModule, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="superadmin-dash">
      <h1>Platform Administration</h1>
      <div class="superadmin-dash__grid">
        @for (section of sections; track section.title) {
          @if (section.link) {
            <a [routerLink]="section.link" class="superadmin-dash__link">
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
      .superadmin-dash {
        max-width: 72rem;
        margin: 2rem auto;
        padding: 0 1rem;
      }
      .superadmin-dash__grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(18rem, 1fr));
        gap: 1.25rem;
        margin-top: 1.5rem;
      }
      .superadmin-dash__link {
        text-decoration: none;
        color: inherit;
        display: block;
      }
      .superadmin-dash__link:hover p-card {
        opacity: 0.85;
      }
    `,
  ],
})
export class SuperadminDashboardComponent {
  protected readonly sections: PlatformSection[] = [
    {
      title: 'Wiki & FAQ',
      description: 'Step-by-step console guides with pictures, and answers to common questions.',
      link: '/wiki',
    },
    {
      title: 'Tenants',
      description: 'Manage tenant organisations, provisioning, and configuration.',
      link: '/tenants',
    },
    {
      title: 'Invite people',
      description:
        'Invite anyone to any organization with a role, by email or a link you paste. Reset the demo.',
      link: '/invites',
    },
    {
      title: 'Global Course Library',
      description: 'Curate and publish courses available across all tenants.',
      link: '/library',
    },
    {
      title: 'Cross-tenant Analytics',
      description: 'Platform-wide usage metrics, completion rates, and learner trends.',
      link: '/analytics',
    },
    {
      title: 'Support tickets',
      description: 'Learner tickets from every organization: answer them and track each to done.',
      link: '/support',
    },
    {
      title: 'Ideas and app feedback',
      description:
        'Feedback about the app from every organization’s Ideas board, plus their other ideas.',
      link: '/ideas',
    },
    {
      title: 'Announcements',
      description:
        'Send news from Soteria Forge to every member of every organization: a notification on the app and a card under Updates.',
      link: '/announcements',
    },
    {
      title: 'Error log',
      description: 'Server errors and app crashes from every organization, with tracebacks.',
      link: '/errors',
    },
    {
      title: 'Audit log',
      description: 'Every tenant and platform event, with CSV export for evidence requests.',
      link: '/audit',
    },
    {
      title: 'Access review',
      description: 'Who holds admin rights, their last sign-in and two-step status.',
      link: '/access-review',
    },
    {
      title: 'Security',
      description: 'Your two-step sign-in and active sessions.',
      link: '/security',
    },
    {
      title: 'Feature Flags',
      description: 'Toggle features per tenant or globally for staged rollouts.',
    },
    {
      title: 'Billing',
      description: 'Subscription plans, invoices, and seat usage across tenants.',
    },
  ];
}
