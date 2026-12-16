import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { SiteProfileService, adminErrorMessage, type SiteProfileSlot } from '@assurance/tenant';
import { TenantService } from '@assurance/auth';

/**
 * Site profile: the plant facts generic courses fill in for this tenant, such as how to
 * report a hazard or where the assembly point is. Lessons write them as `{{site.<key>}}`;
 * a blank field shows learners the generic default instead.
 */
@Component({
  selector: 'assurance-admin-site-profile',
  standalone: true,
  imports: [FormsModule, ButtonModule, InputTextModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="site">
      <h1>Site profile</h1>
      <p class="site__intro">
        Courses such as Forge Manufacturing are written for any plant. Fill in your own facts here
        and learners see them inside the lessons. Leave a field blank to show the generic wording
        under it.
      </p>

      @if (loading()) {
        <p>Loading site profile…</p>
      } @else if (loadError()) {
        <p class="site__error" role="alert">{{ loadError() }}</p>
      } @else {
        <form class="site__form" (ngSubmit)="save()">
          @for (slot of slots(); track slot.key) {
            <div class="site__field">
              <label [for]="'site-' + slot.key">{{ slot.label }}</label>
              <input
                [id]="'site-' + slot.key"
                [name]="slot.key"
                pInputText
                type="text"
                maxlength="200"
                [placeholder]="slot.default"
                [ngModel]="values()[slot.key] ?? ''"
                (ngModelChange)="patch(slot.key, $event)"
              />
              <small>{{ slot.hint }} Blank shows: “{{ slot.default }}”</small>
            </div>
          }
          <div class="site__actions">
            <p-button type="submit" label="Save" [loading]="saving()" />
            @if (saveSuccess()) {
              <span class="site__ok" role="status"
                >Saved. Learners see it on their next lesson.</span
              >
            }
            @if (saveError()) {
              <span class="site__error" role="alert">{{ saveError() }}</span>
            }
          </div>
        </form>
      }
    </section>
  `,
  styles: [
    `
      .site {
        max-width: 44rem;
      }
      .site__intro {
        color: var(--assurance-color-text-muted);
      }
      .site__form {
        display: grid;
        gap: 1.25rem;
        margin-top: 1.5rem;
      }
      .site__field {
        display: grid;
        gap: 0.35rem;
      }
      .site__field label {
        font-weight: 600;
      }
      .site__field small {
        color: var(--assurance-color-text-muted);
      }
      .site__actions {
        display: flex;
        align-items: center;
        gap: 1rem;
        flex-wrap: wrap;
      }
      .site__ok {
        color: #15803d;
      }
      .site__error {
        color: #b91c1c;
      }
    `,
  ],
})
export class SiteProfileComponent implements OnInit {
  private readonly service = inject(SiteProfileService);
  private readonly tenantService = inject(TenantService);

  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly slots = signal<SiteProfileSlot[]>([]);
  protected readonly values = signal<Record<string, string>>({});
  protected readonly saving = signal(false);
  protected readonly saveError = signal<string | null>(null);
  protected readonly saveSuccess = signal(false);

  ngOnInit(): void {
    void this.load();
  }

  protected patch(key: string, value: string): void {
    this.values.set({ ...this.values(), [key]: value });
    this.saveSuccess.set(false);
  }

  private show(slots: SiteProfileSlot[]): void {
    this.slots.set(slots);
    this.values.set(Object.fromEntries(slots.map((s) => [s.key, s.value ?? ''])));
  }

  private async load(): Promise<void> {
    const tid = this.tenantService.tenantId();
    if (!tid) {
      this.loading.set(false);
      return;
    }
    try {
      this.show(await this.service.get(tid));
    } catch (err) {
      this.loadError.set(adminErrorMessage(err, 'Could not load the site profile.'));
    } finally {
      this.loading.set(false);
    }
  }

  protected async save(): Promise<void> {
    const tid = this.tenantService.tenantId();
    if (!tid) return;
    this.saving.set(true);
    this.saveError.set(null);
    this.saveSuccess.set(false);
    try {
      this.show(await this.service.save(tid, this.values()));
      this.saveSuccess.set(true);
    } catch (err) {
      this.saveError.set(adminErrorMessage(err, 'Save failed'));
    } finally {
      this.saving.set(false);
    }
  }
}
