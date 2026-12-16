import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { ArcadeApi, type ApiArcadeSettings } from '@assurance/lms-core';

/**
 * What this tenant lets the Forge Arcade show (docs/arcade.md). Everything starts off.
 * Admins choose for the organization; each learner still chooses for themselves. Boards
 * are shared across companies and show a learner as first initial and last name.
 */
@Component({
  selector: 'assurance-admin-arcade-settings',
  standalone: true,
  imports: [FormsModule, ButtonModule, InputTextModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="arcade-settings">
      <h1>Arcade</h1>
      <p>
        Simulator runs, scored by the server, on boards shared with other organizations. Runs are
        ranked on score and mistakes, never on speed.
      </p>

      @if (error()) {
        <p role="alert" class="arcade-settings__error">{{ error() }}</p>
      }
      @if (form(); as f) {
        <form (ngSubmit)="save()">
          <fieldset>
            <legend>League</legend>
            <label class="arcade-settings__check">
              <input type="checkbox" name="league" [(ngModel)]="f.league" />
              <span>
                Take part in the league. Organizations are ranked by average season points per
                player, and only once at least five of your people have played.
              </span>
            </label>
          </fieldset>

          <fieldset>
            <legend>Public boards</legend>
            <label class="arcade-settings__check">
              <input type="checkbox" name="individuals" [(ngModel)]="f.individuals" />
              <span>
                Let our learners join the public boards, which are shared with other companies. Each
                learner still decides, after confirming they are 18 or over, and appears as first
                initial and last name (for example "J. Lee"). Turning this off takes all of them off
                the boards at once.
              </span>
            </label>
          </fieldset>

          <fieldset>
            <legend>How we appear</legend>
            <label class="arcade-settings__check">
              <input type="checkbox" name="showName" [(ngModel)]="f.showName" />
              <span>Show our organization's name on the boards.</span>
            </label>
            @if (!f.showName) {
              <label class="arcade-settings__field">
                <span>Alias shown instead (optional)</span>
                <input
                  pInputText
                  name="alias"
                  maxlength="60"
                  [(ngModel)]="f.alias"
                  placeholder="Anonymous crew"
                />
              </label>
            }
          </fieldset>

          <p-button type="submit" label="Save" [loading]="saving()" />
          @if (saved()) {
            <span role="status" class="arcade-settings__saved">Saved.</span>
          }
        </form>
        <p class="arcade-settings__note">
          Before turning on public boards, check with your legal or works-council contacts where
          employee monitoring rules apply. Arcade results are never used for compliance records.
        </p>
      } @else if (!error()) {
        <p role="status">Loading…</p>
      }
    </section>
  `,
  styles: [
    `
      .arcade-settings {
        max-width: 44rem;
      }
      fieldset {
        border: 1px solid var(--assurance-color-border, #d0d5dd);
        border-radius: 8px;
        margin: 0 0 16px;
        padding: 12px 16px;
      }
      .arcade-settings__check {
        display: flex;
        gap: 10px;
        align-items: flex-start;
      }
      .arcade-settings__field {
        display: grid;
        gap: 4px;
        margin-top: 12px;
      }
      .arcade-settings__error {
        color: var(--assurance-color-danger, #b42318);
      }
      .arcade-settings__saved {
        margin-left: 12px;
      }
      .arcade-settings__note {
        margin-top: 16px;
        font-size: 0.875rem;
      }
    `,
  ],
})
export class ArcadeSettingsComponent implements OnInit {
  private readonly api = inject(ArcadeApi);
  protected readonly form = signal<ApiArcadeSettings | null>(null);
  protected readonly saving = signal(false);
  protected readonly saved = signal(false);
  protected readonly error = signal('');

  async ngOnInit(): Promise<void> {
    try {
      this.form.set({ ...(await this.api.settings()) });
    } catch {
      this.error.set('Arcade settings are unavailable right now.');
    }
  }

  protected async save(): Promise<void> {
    const f = this.form();
    if (!f) return;
    this.saving.set(true);
    this.saved.set(false);
    this.error.set('');
    try {
      this.form.set({ ...(await this.api.saveSettings({ ...f, alias: f.alias.trim() })) });
      this.saved.set(true);
    } catch (err) {
      const detail =
        err instanceof HttpErrorResponse && err.status === 400 ? err.error?.handle?.[0] : null;
      this.error.set(
        typeof detail === 'string'
          ? `Alias: ${detail}`
          : 'The settings could not be saved. Try again.',
      );
    } finally {
      this.saving.set(false);
    }
  }
}
