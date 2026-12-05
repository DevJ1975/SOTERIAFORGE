import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { AuthService, type ForgeMe } from '@assurance/auth';
import { AdminDashboardComponent } from './admin-dashboard.component';

function me(identityNumber: string | null): ForgeMe {
  return {
    member: {
      id: 'm1',
      uid: 'm1',
      tenantId: 'acme',
      email: 'boss@acme.example',
      displayName: 'Boss',
      role: 'tenant_admin',
      status: 'active',
    },
    tenant: { id: 'acme', name: 'Acme', status: 'active', branding: {}, identityNumber },
    canAuthor: true,
  };
}

async function render(identityNumber: string | null) {
  const state = signal<ForgeMe | null>(me(identityNumber));
  await TestBed.configureTestingModule({
    imports: [AdminDashboardComponent],
    providers: [provideRouter([]), { provide: AuthService, useValue: { me: state } }],
  }).compileComponents();
  const fixture = TestBed.createComponent(AdminDashboardComponent);
  fixture.detectChanges();
  return fixture;
}

describe('AdminDashboardComponent Tenant ID', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('shows the Tenant ID in two groups of three with a hint', async () => {
    const fixture = await render('482917');
    const card = (fixture.nativeElement as HTMLElement).querySelector('[data-testid="tenant-id"]');
    expect(card?.textContent).toContain('482 917');
    expect(card?.textContent).toContain('desktop app to Acme');
  });

  it('copies the plain six digits', async () => {
    const writeText = jest.fn().mockResolvedValue(undefined);
    Object.assign(navigator, { clipboard: { writeText } });
    const fixture = await render('482917');
    const button = (fixture.nativeElement as HTMLElement).querySelector(
      '[data-testid="tenant-id"] button',
    ) as HTMLButtonElement;
    button.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(writeText).toHaveBeenCalledWith('482917');
    expect(fixture.nativeElement.textContent).toContain('Tenant ID copied');
  });

  it('shows no card when the tenant has no number', async () => {
    const fixture = await render(null);
    expect(
      (fixture.nativeElement as HTMLElement).querySelector('[data-testid="tenant-id"]'),
    ).toBeNull();
  });
});
