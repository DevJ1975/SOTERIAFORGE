import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  OnInit,
  PLATFORM_ID,
  inject,
  signal,
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { STOREFRONT_ENV } from '../../environments/storefront-environment';
import { missingFields, rescueTyped, typedValues } from '../core/form-rescue';
import { SUPPORT_EMAIL, SUPPORT_ROLES, SUPPORT_TOPICS } from '../core/support-content';

type State = 'idle' | 'sending' | 'sent' | 'error';

/**
 * Support request. Posts to `/api/public/leads` with kind "support"; the API stores it
 * and forwards it to GoHighLevel as a contact tagged sf-support with a note (no deal).
 */
@Component({
  selector: 'sf-support-form',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (state() === 'sent') {
      <div class="demo-form demo-form--done" role="status">
        <p class="demo-form__done-title">Got it. We're on it.</p>
        <p>
          Your request is with our support team. We reply within one business day, usually sooner,
          at the email you gave us.
        </p>
      </div>
    } @else {
      <form class="demo-form" [formGroup]="form" (ngSubmit)="submit()" novalidate>
        <div class="demo-form__row">
          <label>
            Your name
            <input formControlName="name" autocomplete="name" required />
          </label>
          <label>
            Email
            <input formControlName="email" type="email" autocomplete="email" required />
          </label>
        </div>
        <div class="demo-form__row">
          <label>
            <span>Company <span class="demo-form__optional">(if you know it)</span></span>
            <input formControlName="company" autocomplete="organization" />
          </label>
          <label>
            <span>Phone <span class="demo-form__optional">(optional)</span></span>
            <input formControlName="phone" type="tel" autocomplete="tel" />
          </label>
        </div>
        <fieldset>
          <legend>I'm a</legend>
          <div class="seg">
            @for (role of roles; track role) {
              <label class="seg__opt">
                <input type="radio" formControlName="role" [value]="role" />
                <span>{{ role }}</span>
              </label>
            }
          </div>
        </fieldset>
        <fieldset>
          <legend>What's it about?</legend>
          <div class="chips">
            @for (topic of topics; track topic) {
              <button
                type="button"
                class="chip"
                [class.is-on]="form.controls.topic.value === topic"
                [attr.aria-pressed]="form.controls.topic.value === topic"
                (click)="form.controls.topic.setValue(topic)"
              >
                {{ topic }}
              </button>
            }
          </div>
        </fieldset>
        <label>
          How can we help?
          <textarea
            formControlName="message"
            rows="4"
            maxlength="2000"
            required
            placeholder="What happened, and on which device?"
          ></textarea>
        </label>
        <!-- Honeypot: hidden from people; bots fill it in. -->
        <label class="demo-form__trap" aria-hidden="true">
          Website
          <input formControlName="website" tabindex="-1" autocomplete="off" />
        </label>
        @if (state() === 'error') {
          <p class="demo-form__error" role="alert">
            {{ error() }}
            <a [href]="'mailto:' + email">{{ email }}</a>
          </p>
        }
        <button
          type="submit"
          class="site-btn site-btn--ember site-btn--lg"
          [disabled]="state() === 'sending'"
        >
          {{ state() === 'sending' ? 'Sending…' : 'Send to support' }}
        </button>
        <p class="demo-form__fine">
          Please don't include passwords or PINs. We reply within one business day.
        </p>
      </form>
    }
  `,
})
export class SupportFormComponent implements OnInit {
  private readonly env = inject(STOREFRONT_ENV);
  private readonly http = inject(HttpClient);
  private readonly fb = inject(NonNullableFormBuilder);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  /** Anything typed before hydration (see form-rescue.ts). */
  private readonly early = isPlatformBrowser(inject(PLATFORM_ID)) ? typedValues(this.host) : {};

  protected readonly email = SUPPORT_EMAIL;
  protected readonly roles = SUPPORT_ROLES;
  protected readonly topics = SUPPORT_TOPICS;
  protected readonly state = signal<State>('idle');
  protected readonly error = signal('');

  protected readonly form = this.fb.group({
    name: ['', [Validators.required, Validators.maxLength(200)]],
    email: ['', [Validators.required, Validators.email]],
    company: ['', Validators.maxLength(200)],
    phone: ['', Validators.maxLength(40)],
    role: [''],
    topic: [''],
    message: ['', [Validators.required, Validators.maxLength(2000)]],
    website: [''],
  });

  ngOnInit(): void {
    rescueTyped(this.form, this.early);
  }

  protected async submit(): Promise<void> {
    rescueTyped(this.form, typedValues(this.host));
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      const missing = missingFields(this.form, {
        name: 'your name',
        email: 'a valid email',
        message: 'what you need help with',
      });
      this.error.set(`Please add ${missing}. Or email`);
      this.state.set('error');
      return;
    }
    this.state.set('sending');
    const { role, topic, ...rest } = this.form.getRawValue();
    const interest = [topic, role && `(${role.toLowerCase()})`].filter(Boolean).join(' ');
    try {
      await firstValueFrom(
        this.http.post(`${this.env.apiBaseUrl}/api/public/leads`, {
          ...rest,
          kind: 'support',
          interest: interest.slice(0, 200),
        }),
      );
      this.state.set('sent');
    } catch (err) {
      this.error.set(
        err instanceof HttpErrorResponse && err.status === 429
          ? "You've sent a few requests already. Please try again later or email"
          : "We couldn't send that. Please check your details and try again, or email",
      );
      this.state.set('error');
    }
  }
}
