import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, OnInit, inject, input, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { STOREFRONT_ENV } from '../../environments/storefront-environment';
import { PLACEHOLDER_COURSES } from '../core/catalog-data';
import { SeoService } from '../core/seo.service';

export const TEAM_SIZES = ['1-10', '11-50', '51-200', '201-1000', '1000+'] as const;

type State = 'idle' | 'sending' | 'sent' | 'error';

/**
 * "Talk to us": a team asks about Forge. Posts to the API (`/api/public/leads`),
 * which keeps the lead and syncs it to the CRM.
 */
@Component({
  selector: 'assurance-contact',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="contact">
      <h1>Talk to us</h1>
      @if (state() === 'sent') {
        <p class="contact__done" role="status">
          Thanks! We got your message and will be in touch within one business day.
        </p>
      } @else {
        <p class="contact__intro">
          Tell us about your team and what you need. We'll get back to you within one business day.
        </p>
        <form [formGroup]="form" (ngSubmit)="submit()" novalidate>
          <label>
            Your name
            <input formControlName="name" autocomplete="name" required />
          </label>
          <label>
            Work email
            <input formControlName="email" type="email" autocomplete="email" required />
          </label>
          <label>
            Company
            <input formControlName="company" autocomplete="organization" required />
          </label>
          <label>
            <span>Phone <span class="contact__optional">(optional)</span></span>
            <input formControlName="phone" type="tel" autocomplete="tel" />
          </label>
          <label>
            <span>Team size <span class="contact__optional">(optional)</span></span>
            <select formControlName="teamSize">
              <option value="">Choose one</option>
              @for (size of teamSizes; track size) {
                <option [value]="size">{{ size }} people</option>
              }
            </select>
          </label>
          <label>
            <span>What do you need? <span class="contact__optional">(optional)</span></span>
            <textarea formControlName="message" rows="4" maxlength="2000"></textarea>
          </label>
          <!-- Honeypot: hidden from people; bots fill it in. -->
          <label class="contact__trap" aria-hidden="true">
            Website
            <input formControlName="website" tabindex="-1" autocomplete="off" />
          </label>
          <label class="contact__check">
            <input type="checkbox" formControlName="marketingOptIn" />
            Send me safety-training news and offers. You can unsubscribe at any time.
          </label>
          @if (state() === 'error') {
            <p class="contact__error" role="alert">{{ error() }}</p>
          }
          <button type="submit" [disabled]="state() === 'sending'">
            {{ state() === 'sending' ? 'Sending…' : 'Send' }}
          </button>
        </form>
        <p class="contact__alt">
          Prefer email? Write to <a [href]="'mailto:' + env.contactEmail">{{ env.contactEmail }}</a
          >.
        </p>
      }
    </section>
  `,
  styles: [
    `
      .contact {
        max-width: 36rem;
        margin: clamp(1.5rem, 5vw, 3rem) auto;
        padding: 0 1rem;
      }
      .contact h1 {
        font-size: clamp(1.5rem, 5vw, 2.25rem);
      }
      form {
        display: grid;
        gap: 1rem;
      }
      label {
        display: grid;
        gap: 0.35rem;
        font-weight: 600;
      }
      input,
      select,
      textarea {
        font: inherit;
        font-weight: 400;
        min-height: 44px;
        padding: 0.5rem 0.75rem;
        border: 1px solid #c4c9d0;
        border-radius: 6px;
      }
      .contact__optional {
        font-weight: 400;
        color: var(--text-color-secondary, #6c757d);
      }
      .contact__check {
        display: flex;
        align-items: flex-start;
        gap: 0.5rem;
        font-weight: 400;
      }
      .contact__check input {
        min-height: auto;
        margin-top: 0.25rem;
      }
      .contact__trap {
        position: absolute;
        left: -10000px;
        width: 1px;
        height: 1px;
        overflow: hidden;
      }
      button {
        justify-self: start;
        min-height: 44px;
        padding: 0 1.5rem;
        border: 0;
        border-radius: 6px;
        background: var(--sf-ember);
        color: #fff;
        font: inherit;
        font-weight: 600;
        cursor: pointer;
      }
      button[disabled] {
        opacity: 0.7;
        cursor: progress;
      }
      .contact__error {
        color: #b42318;
      }
      .contact__alt {
        margin-top: 1.5rem;
        color: var(--text-color-secondary, #6c757d);
      }
    `,
  ],
})
export class ContactComponent implements OnInit {
  protected readonly env = inject(STOREFRONT_ENV);
  private readonly http = inject(HttpClient);
  private readonly fb = inject(NonNullableFormBuilder);

  /** `?course=<catalog id>` from a catalog card. */
  readonly course = input<string>();

  protected readonly teamSizes = TEAM_SIZES;
  protected readonly state = signal<State>('idle');
  protected readonly error = signal('');

  protected readonly form = this.fb.group({
    name: ['', [Validators.required, Validators.maxLength(200)]],
    email: ['', [Validators.required, Validators.email]],
    company: ['', [Validators.required, Validators.maxLength(200)]],
    phone: ['', Validators.maxLength(40)],
    teamSize: [''],
    message: ['', Validators.maxLength(2000)],
    website: [''],
    marketingOptIn: [false],
  });

  constructor() {
    inject(SeoService).setSeo({
      title: 'Talk to us — Soteria Forge',
      description: 'Tell us about your team and the safety training you need.',
      path: '/contact',
      type: 'website',
    });
  }

  ngOnInit(): void {
    const course = PLACEHOLDER_COURSES.find((c) => c.id === this.course());
    if (course) {
      this.form.controls.message.setValue(`We're interested in "${course.title}".`);
    }
  }

  protected async submit(): Promise<void> {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      this.error.set('Please fill in your name, a valid work email and your company.');
      this.state.set('error');
      return;
    }
    this.state.set('sending');
    const course = PLACEHOLDER_COURSES.find((c) => c.id === this.course());
    try {
      await firstValueFrom(
        this.http.post(`${this.env.apiBaseUrl}/api/public/leads`, {
          ...this.form.getRawValue(),
          interest: course?.title ?? '',
        }),
      );
      this.state.set('sent');
    } catch (err) {
      this.error.set(
        err instanceof HttpErrorResponse && err.status === 429
          ? "You've sent a few messages already. Please try again later or email us."
          : "We couldn't send that. Please check your details and try again, or email us.",
      );
      this.state.set('error');
    }
  }
}
