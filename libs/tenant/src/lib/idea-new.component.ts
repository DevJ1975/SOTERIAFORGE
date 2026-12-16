import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { adminErrorMessage } from './admin-api';
import { IDEA_CATEGORY_HELP, type IdeaCategory, IdeasService } from './ideas-api';
import { ANONYMOUS_HELP, SAFETY_CALLOUT } from './ideas-safety';

const CATEGORY_ORDER: { value: IdeaCategory; label: string }[] = [
  { value: 'safety', label: 'Safety at my site' },
  { value: 'training', label: 'Training or a course idea' },
  { value: 'workplace', label: 'Making work better' },
  { value: 'app', label: 'This app' },
];

/**
 * "Post an idea": pick a topic, give it a title and the details, say where (optional),
 * and choose whether to post anonymously.
 *
 * Picking "Safety at my site" shows the urgent-hazard callout (ideas-safety.ts) above
 * the title, so a worker reads it before they write, not after they've posted.
 */
@Component({
  selector: 'assurance-idea-new',
  standalone: true,
  imports: [FormsModule, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="inew">
      <a class="ideas__back" routerLink="/ideas">← Ideas</a>
      <h1>Post an idea</h1>
      <p class="ideas__lede">
        Everyone at your company can see it, vote for it and comment. Your admins answer on the
        idea’s page.
      </p>
      <form (ngSubmit)="submit()" class="inew__form">
        <fieldset class="inew__cats">
          <legend>What is it about?</legend>
          @for (c of categories; track c.value) {
            <label class="inew__cat" [class.inew__cat--on]="category() === c.value">
              <input
                type="radio"
                name="category"
                [value]="c.value"
                [checked]="category() === c.value"
                (change)="category.set(c.value)"
              />
              <span class="inew__cat-name">{{ c.label }}</span>
              <span class="inew__cat-help">{{ help[c.value] }}</span>
            </label>
          }
        </fieldset>

        @if (category() === 'safety') {
          <aside class="isafety" role="note" data-testid="safety-callout">
            <p class="isafety__title">{{ callout.title }}</p>
            <ul>
              @for (p of callout.points; track $index) {
                <li>{{ p }}</li>
              }
            </ul>
            <p class="isafety__footer">{{ callout.footer }}</p>
          </aside>
        }

        <label class="inew__field">
          Title
          <input
            name="title"
            [(ngModel)]="title"
            maxlength="150"
            required
            placeholder="For example: Mirror at the blind corner by dock 4"
          />
        </label>
        <label class="inew__field">
          Tell us more
          <textarea
            name="body"
            rows="6"
            maxlength="3000"
            [(ngModel)]="body"
            required
            placeholder="What’s the problem or the chance to do better? What would you change?"
          ></textarea>
        </label>
        <label class="inew__field">
          <span>Where? <span class="inew__optional">(optional)</span></span>
          <input
            name="location"
            [(ngModel)]="location"
            maxlength="120"
            placeholder="Building, line, aisle or dock door"
          />
        </label>

        <label class="inew__anon">
          <input type="checkbox" name="anonymous" [(ngModel)]="anonymous" />
          <span>
            <strong>Post anonymously</strong>
            <span class="inew__anon-help">{{ anonymousHelp }}</span>
          </span>
        </label>

        @if (error()) {
          <p class="ideas__error" role="alert">{{ error() }}</p>
        }
        <div class="inew__actions">
          <button
            type="submit"
            class="sf-btn sf-btn--primary"
            [disabled]="busy() || !title.trim() || !body.trim()"
          >
            {{ busy() ? 'Posting…' : 'Post idea' }}
          </button>
          <a class="sf-btn sf-btn--secondary" routerLink="/ideas">Cancel</a>
        </div>
      </form>
    </section>
  `,
  styleUrl: './ideas.css',
})
export class IdeaNewComponent {
  private readonly api = inject(IdeasService);
  private readonly router = inject(Router);

  protected readonly categories = CATEGORY_ORDER;
  protected readonly help = IDEA_CATEGORY_HELP;
  protected readonly callout = SAFETY_CALLOUT;
  protected readonly anonymousHelp = ANONYMOUS_HELP;

  protected readonly category = signal<IdeaCategory>('workplace');
  protected readonly busy = signal(false);
  protected readonly error = signal<string | null>(null);
  protected title = '';
  protected body = '';
  protected location = '';
  protected anonymous = false;

  protected async submit(): Promise<void> {
    if (this.busy() || !this.title.trim() || !this.body.trim()) return;
    this.busy.set(true);
    this.error.set(null);
    try {
      const idea = await this.api.post({
        title: this.title,
        body: this.body,
        category: this.category(),
        location: this.location,
        anonymous: this.anonymous,
      });
      await this.router.navigate(['/ideas', idea.id]);
    } catch (err) {
      this.error.set(adminErrorMessage(err, "Couldn't post your idea. Try again."));
    } finally {
      this.busy.set(false);
    }
  }
}
