import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import { firstValueFrom } from 'rxjs';

interface Approved {
  label: string;
  name: string;
}

/**
 * Link a VR headset (Meta Quest) to this account. The headset app shows a short code;
 * the learner types it here, where they are already signed in, and the headset signs
 * in as them (apps/accounts/headset.py, docs/quest-headset.md).
 */
@Component({
  selector: 'assurance-headset-link',
  standalone: true,
  imports: [FormsModule, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="hs">
      <a class="hs__back" routerLink="/profile">← Profile</a>
      <h1>Link a VR headset</h1>
      @if (done(); as linked) {
        <div class="sf-card hs__done" role="status">
          <h2>{{ linked.label }} is linked</h2>
          <p>
            The headset is now signed in as {{ linked.name }}. Pick a lesson there; your results
            show up in your courses here.
          </p>
          <p class="hs__hint">
            To sign the headset out, use Sign out in the headset app, or Security, Sign out
            everywhere.
          </p>
          <a class="sf-btn sf-btn--primary" routerLink="/courses">My courses</a>
        </div>
      } @else {
        <ol class="hs__steps">
          <li>Put on the headset and open the Soteria Forge app.</li>
          <li>
            Choose <b>Sign in to Soteria Forge</b>. A code like <code>KQ7F-M3TX</code> appears.
          </li>
          <li>Type that code here.</li>
        </ol>
        <form class="hs__form" (ngSubmit)="link()">
          <label for="hs-code">Code on the headset</label>
          <input
            id="hs-code"
            name="code"
            [(ngModel)]="code"
            required
            maxlength="12"
            autocomplete="off"
            autocapitalize="characters"
            spellcheck="false"
            placeholder="XXXX-XXXX"
          />
          @if (error()) {
            <p class="hs__error" role="alert">{{ error() }}</p>
          }
          <button
            type="submit"
            class="sf-btn sf-btn--primary"
            [disabled]="busy() || code.trim().length < 8"
          >
            {{ busy() ? 'Linking…' : 'Link headset' }}
          </button>
        </form>
      }
    </section>
  `,
  styles: [
    `
      .hs {
        max-width: 36rem;
        margin: 1.5rem auto;
        padding: 0 1rem;
      }
      .hs__back {
        display: inline-block;
        min-height: 44px;
        line-height: 44px;
        font-weight: 600;
      }
      .hs__steps {
        color: var(--sf-ink-2);
        line-height: 1.6;
      }
      .hs__form {
        display: grid;
        gap: var(--sf-space-2);
      }
      .hs__form label {
        font-weight: var(--sf-weight-semibold);
      }
      .hs__form input {
        min-height: 56px;
        padding: 0.6rem 0.75rem;
        border: 1.5px solid var(--sf-line);
        border-radius: var(--sf-radius-md);
        font: inherit;
        font-size: 28px;
        letter-spacing: 0.12em;
        text-transform: uppercase;
        background: var(--sf-surface);
      }
      .hs__form .sf-btn {
        justify-self: start;
        margin-top: var(--sf-space-2);
      }
      .hs__error {
        color: var(--sf-danger);
      }
      .hs__done {
        padding: var(--sf-space-4);
      }
      .hs__hint {
        color: var(--sf-ink-2);
        font-size: 0.9rem;
      }
    `,
  ],
})
export class HeadsetLinkComponent {
  private readonly http = inject(HttpClient);
  private readonly env = inject(ASSURANCE_ENV);

  protected code = inject(ActivatedRoute).snapshot.queryParamMap.get('code') ?? '';
  protected readonly busy = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly done = signal<Approved | null>(null);

  async link(): Promise<void> {
    this.busy.set(true);
    this.error.set(null);
    try {
      const url = forgeApiUrl(this.env.apiBaseUrl ?? '', '/api/auth/headset/approve');
      this.done.set(await firstValueFrom(this.http.post<Approved>(url, { userCode: this.code })));
    } catch (e) {
      const detail = e instanceof HttpErrorResponse ? (e.error?.detail as string | undefined) : '';
      this.error.set(
        detail ||
          (e instanceof HttpErrorResponse && e.status === 429
            ? 'Too many tries. Wait a few minutes and try again.'
            : "That code didn't work. Check the code on the headset, or start again there."),
      );
    } finally {
      this.busy.set(false);
    }
  }
}
