import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { AnnouncementsApi } from '@assurance/lms-core';
import { TenantsService } from '../services/tenants.service';
import { PlatformAnnouncementsComponent } from './announcements.component';

describe('PlatformAnnouncementsComponent', () => {
  let fixture: ComponentFixture<PlatformAnnouncementsComponent>;
  const api = { platformSends: jest.fn(), sendToCompanies: jest.fn() };
  const tenants = { list: jest.fn() };
  const el = () => fixture.nativeElement as HTMLElement;

  async function settle(): Promise<void> {
    await new Promise((resolve) => setTimeout(resolve));
    await fixture.whenStable();
    fixture.detectChanges();
  }

  async function type(selector: string, value: string): Promise<void> {
    const input = el().querySelector<HTMLInputElement | HTMLTextAreaElement>(selector)!;
    input.value = value;
    input.dispatchEvent(new Event('input'));
    await settle();
  }

  beforeEach(async () => {
    jest.resetAllMocks();
    jest.spyOn(window, 'confirm').mockReturnValue(true);
    api.platformSends.mockResolvedValue([]);
    tenants.list.mockResolvedValue([
      { id: 'acme', name: 'Acme', status: 'active' },
      { id: 'gone', name: 'Gone', status: 'suspended' },
    ]);
    await TestBed.configureTestingModule({
      imports: [PlatformAnnouncementsComponent],
      providers: [
        provideRouter([]),
        { provide: AnnouncementsApi, useValue: api },
        { provide: TenantsService, useValue: tenants },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(PlatformAnnouncementsComponent);
    fixture.detectChanges();
    await settle();
  });

  it('sends to every active company by default', async () => {
    await type('input[name="title"]', 'New app version');
    await type('textarea[name="body"]', 'Update today.');
    api.sendToCompanies.mockResolvedValue({ batch: 'b', companies: 4, pushedTo: 80 });
    el().querySelector('form')!.dispatchEvent(new Event('submit'));
    await settle();
    expect(api.sendToCompanies).toHaveBeenCalledWith(
      expect.objectContaining({ title: 'New app version', tenants: [] }),
    );
    expect(el().textContent).toContain('Sent to 4 companies; 80 people notified.');
  });

  it('lists only active companies to pick from', async () => {
    const some = el().querySelectorAll<HTMLInputElement>('input[name="scope"]')[1];
    some.click();
    await settle();
    expect(el().textContent).toContain('Acme (acme)');
    expect(el().textContent).not.toContain('Gone (gone)');
  });
});
