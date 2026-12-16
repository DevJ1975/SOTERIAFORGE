import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  OnInit,
  PLATFORM_ID,
  inject,
  input,
  signal,
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { STOREFRONT_ENV } from '../../environments/storefront-environment';
import { PLACEHOLDER_COURSES } from '../core/catalog-data';
import { missingFields, rescueTyped, typedValues } from '../core/form-rescue';

export const TEAM_SIZES = ['1-10', '11-50', '51-200', '201-1000', '1000+'] as const;
export const DEMO_TOPICS = [
  'Forklift simulator',
  'Forge Immersive live classes',
  'Zoom live classes',
  'Crew games',
  'Training matrix',
  'Compliance reports',
  'iPhone and iPad app',
  'Course builder',
  'Otis AI tutor',
] as const;

type State = 'idle' | 'sending' | 'sent' | 'error';

/**
 * Book a demo / start the 90-day trial. Posts to the Forge API (`/api/public/leads`),
 * which stores the lead and forwards it to GoHighLevel; Forge itself has no self-serve
 * sign-up.
 */
@Component({
  selector: 'sf-demo-form',
  standalone: true,
  imports: [ReactiveFormsModule, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (state() === 'sent') {
      <div class="demo-form demo-form--done" role="status">
        <p class="demo-form__done-title">Thanks! You're on the list.</p>
        <p>
          We got your request and will reach out within one business day to set up your demo. Your
          free 90-day trial starts right after it.
        </p>
        <p>While you wait:</p>
        <ul class="demo-form__next">
          <li><a routerLink="/" fragment="tour">Watch the 4-minute tour</a></li>
          <li><a routerLink="/" fragment="immersive">See the forklift simulator</a></li>
        </ul>
      </div>
    } @else {
      <form class="demo-form" [formGroup]="form" (ngSubmit)="submit()" novalidate>
        <div class="demo-form__row">
          <label>
            Your name
            <input formControlName="name" autocomplete="name" required />
          </label>
          <label>
            Work email
            <input formControlName="email" type="email" autocomplete="email" required />
          </label>
        </div>
        <div class="demo-form__row">
          <label>
            Company
            <input formControlName="company" autocomplete="organization" required />
          </label>
          <label>
            <span>Phone <span class="demo-form__optional">(optional)</span></span>
            <input formControlName="phone" type="tel" autocomplete="tel" />
          </label>
        </div>
        <fieldset class="demo-form__sizes">
          <legend>Team size <span class="demo-form__optional">(optional)</span></legend>
          <div class="seg">
            @for (size of teamSizes; track size) {
              <label class="seg__opt">
                <input type="radio" formControlName="teamSize" [value]="size" />
                <span>{{ size }}</span>
              </label>
            }
          </div>
        </fieldset>
        <fieldset class="demo-form__topics">
          <legend>
            What would you like to see? <span class="demo-form__optional">(optional)</span>
          </legend>
          <div class="chips">
            @for (topic of topics; track topic) {
              <button
                type="button"
                class="chip"
                [class.is-on]="picked().includes(topic)"
                [attr.aria-pressed]="picked().includes(topic)"
                (click)="toggle(topic)"
              >
                {{ topic }}
              </button>
            }
          </div>
        </fieldset>
        <label>
          <span>Anything else? <span class="demo-form__optional">(optional)</span></span>
          <textarea formControlName="message" rows="3" maxlength="2000"></textarea>
        </label>
        <!-- Honeypot: hidden from people; bots fill it in. -->
        <label class="demo-form__trap" aria-hidden="true">
          Website
          <input formControlName="website" tabindex="-1" autocomplete="off" />
        </label>
        <label class="demo-form__check">
          <input type="checkbox" formControlName="marketingOptIn" />
          Send me safety-training news and offers. You can unsubscribe at any time.
        </label>
        @if (state() === 'error') {
          <p class="demo-form__error" role="alert">
            {{ error() }}
            <a [href]="'mailto:' + env.contactEmail">{{ env.contactEmail }}</a>
          </p>
        }
        <button
          type="submit"
          class="site-btn site-btn--ember site-btn--lg"
          [disabled]="state() === 'sending'"
        >
          {{ state() === 'sending' ? 'Sending…' : submitLabel() }}
        </button>
        <p class="demo-form__fine">
          No credit card. We reply within one business day. See our
          <a routerLink="/privacy">privacy notice</a>.
        </p>
      </form>
    }
  `,
})
export class DemoFormComponent implements OnInit {
  protected readonly env = inject(STOREFRONT_ENV);
  private readonly http = inject(HttpClient);
  private readonly fb = inject(NonNullableFormBuilder);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  /** Anything typed before hydration (see form-rescue.ts). */
  private readonly early = isPlatformBrowser(inject(PLATFORM_ID)) ? typedValues(this.host) : {};

  /** A catalog course id, when the visitor came from a course card. */
  readonly course = input<string>();
  readonly submitLabel = input('Book my demo');

  protected readonly teamSizes = TEAM_SIZES;
  protected readonly topics = DEMO_TOPICS;
  protected readonly picked = signal<string[]>([]);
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

  ngOnInit(): void {
    const course = PLACEHOLDER_COURSES.find((c) => c.id === this.course());
    if (course) {
      this.form.controls.message.setValue(`We're interested in "${course.title}".`);
    }
    rescueTyped(this.form, this.early);
  }

  protected toggle(topic: string): void {
    this.picked.update((p) => (p.includes(topic) ? p.filter((t) => t !== topic) : [...p, topic]));
  }

  protected async submit(): Promise<void> {
    rescueTyped(this.form, typedValues(this.host));
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      const missing = missingFields(this.form, {
        name: 'your name',
        email: 'a valid work email',
        company: 'your company',
      });
      this.error.set(`Please add ${missing}. Or email`);
      this.state.set('error');
      return;
    }
    this.state.set('sending');
    const course = PLACEHOLDER_COURSES.find((c) => c.id === this.course());
    const interest = (course?.title ?? this.picked().join(', ')).slice(0, 200);
    try {
      await firstValueFrom(
        this.http.post(`${this.env.apiBaseUrl}/api/public/leads`, {
          ...this.form.getRawValue(),
          interest,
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
