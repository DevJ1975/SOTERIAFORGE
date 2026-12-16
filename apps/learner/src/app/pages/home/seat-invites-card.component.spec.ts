import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { TenantService } from '@assurance/auth';
import { ProgramsApi, type SeatInviteSummary } from '@assurance/lms-core';
import { SeatInvitesCardComponent } from './seat-invites-card.component';

const invite: SeatInviteSummary = {
  id: 'inv-1',
  companyName: 'Acme Logistics',
  offering: {
    id: 'off-1',
    name: 'January cohort',
    startsOn: '2027-01-12',
    endsOn: null,
    timezone: 'America/Chicago',
    program: { id: 'p1', slug: 'forklift', title: 'Forklift Operator', kind: 'cohort', hours: 8 },
  },
};

async function setup(tenantId: string, api: Partial<ProgramsApi>) {
  await TestBed.configureTestingModule({
    imports: [SeatInvitesCardComponent],
    providers: [
      provideRouter([]),
      { provide: TenantService, useValue: { tenantId: () => tenantId } },
      { provide: ProgramsApi, useValue: api },
    ],
  }).compileComponents();
  const fixture = TestBed.createComponent(SeatInvitesCardComponent);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return fixture;
}

describe('SeatInvitesCardComponent', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('stays silent outside the academy tenant', async () => {
    const mine = jest.fn();
    const fixture = await setup('acme', { mine });
    expect(mine).not.toHaveBeenCalled();
    expect(fixture.nativeElement.textContent.trim()).toBe('');
  });

  it('shows a pending invite and accepts it', async () => {
    const answerInvite = jest.fn().mockResolvedValue(null);
    const fixture = await setup('academy', {
      mine: jest.fn().mockResolvedValue({ classes: [], coordinating: [], invites: [invite] }),
      answerInvite,
    });
    const el: HTMLElement = fixture.nativeElement;
    expect(el.textContent).toContain('Acme Logistics');
    expect(el.textContent).toContain('Forklift Operator');

    const accept = [...el.querySelectorAll('button')].find((b) =>
      b.textContent?.includes('Accept'),
    );
    accept?.click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(answerInvite).toHaveBeenCalledWith('inv-1', true);
    expect(el.textContent).toContain("You're in Forklift Operator");
    expect(el.querySelectorAll('li').length).toBe(0);
  });

  it('shows the server message when an answer is refused', async () => {
    const fixture = await setup('academy', {
      mine: jest
        .fn()
        .mockResolvedValueOnce({ classes: [], coordinating: [], invites: [invite] })
        .mockResolvedValue({ classes: [], coordinating: [], invites: [] }),
      answerInvite: jest.fn(async () => {
        throw { error: ['This registration was cancelled.'] };
      }),
    });
    const el: HTMLElement = fixture.nativeElement;
    const decline = [...el.querySelectorAll('button')].find((b) =>
      b.textContent?.includes('Decline'),
    );
    decline?.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(el.querySelector('[role="alert"]')?.textContent).toContain('registration was cancelled');
  });
});
