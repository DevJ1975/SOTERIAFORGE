import { ComponentFixture, TestBed } from '@angular/core/testing';
import { signal } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { provideRouter } from '@angular/router';
import { AuthService, type ForgeMe } from '@assurance/auth';
import { GamificationApi, ProfileApi } from '@assurance/lms-core';
import { AVATAR_PRESETS } from '@assurance/shared';
import { ProfileComponent } from './profile.component';

const me = (avatar = '', avatarUrl: string | null = null): ForgeMe => ({
  member: {
    id: 'm1',
    uid: 'm1',
    tenantId: 'lakewood',
    email: '',
    username: 'jordan.reyes',
    displayName: 'Jordan Reyes',
    avatar,
    role: 'learner',
    status: 'active',
  },
  tenant: null,
  canAuthor: false,
  avatarUrl,
});

describe('ProfileComponent', () => {
  let fixture: ComponentFixture<ProfileComponent>;
  const meState = signal<ForgeMe | null>(me());
  const reloadMe = jest.fn();
  const choosePreset = jest.fn();
  const clear = jest.fn();
  const el = () => fixture.nativeElement as HTMLElement;
  const radios = () => Array.from(el().querySelectorAll<HTMLButtonElement>('[role="radio"]'));
  const status = () => el().querySelector('[role="status"]')?.textContent?.trim();
  async function settle(): Promise<void> {
    await new Promise((resolve) => setTimeout(resolve));
    await fixture.whenStable();
    fixture.detectChanges();
  }

  beforeEach(async () => {
    meState.set(me());
    reloadMe.mockReset().mockImplementation(async () => meState.set(me('preset:welder')));
    choosePreset.mockReset().mockResolvedValue({ avatar: 'preset:welder', avatarUrl: null });
    clear.mockReset().mockResolvedValue({ avatar: '', avatarUrl: null });
    await TestBed.configureTestingModule({
      imports: [ProfileComponent],
      providers: [
        provideRouter([]),
        {
          provide: AuthService,
          useValue: {
            me: meState,
            principal: signal({ uid: 'm1', displayName: 'Jordan Reyes' }),
            reloadMe,
          },
        },
        { provide: GamificationApi, useValue: { progress: jest.fn() } },
        { provide: ProfileApi, useValue: { choosePreset, clear, uploadPhoto: jest.fn() } },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(ProfileComponent);
    fixture.detectChanges();
  });

  it('shows initials, the sign-in id and every preset avatar', () => {
    expect(el().querySelector('.pf__initials')?.textContent?.trim()).toBe('JR');
    expect(el().textContent).toContain('jordan.reyes');
    expect(radios()).toHaveLength(AVATAR_PRESETS.length);
    expect(radios().every((r) => r.getAttribute('aria-checked') === 'false')).toBe(true);
  });

  it('picks a preset, reloads the profile and marks it chosen', async () => {
    radios()
      .find((r) => r.textContent?.includes('Welder'))!
      .click();
    await settle();
    expect(choosePreset).toHaveBeenCalledWith('welder');
    expect(reloadMe).toHaveBeenCalled();
    const welder = radios().find((r) => r.textContent?.includes('Welder'))!;
    expect(welder.getAttribute('aria-checked')).toBe('true');
    // The big picture animates; the picker grid stays still.
    expect(el().querySelector<HTMLImageElement>('.pf__big img')?.getAttribute('src')).toBe(
      'assets/avatars/live/welder.svg',
    );
    expect(welder.querySelector('img')?.getAttribute('src')).toBe('assets/avatars/welder.svg');
    expect(status()).toBe('Welder is your new picture.');
  });

  it('shows the server message when a save fails', async () => {
    const refused = new HttpErrorResponse({
      status: 400,
      error: { preset: ['Pick one of the avatars shown.'] },
    });
    choosePreset.mockImplementation(async () => {
      throw refused;
    });
    radios()[0].click();
    await settle();
    expect(status()).toBe('Pick one of the avatars shown.');
  });

  it('offers to go back to initials once a picture is set', async () => {
    meState.set(me('photo', 'https://files.example/p.jpg'));
    fixture.detectChanges();
    expect(el().querySelector<HTMLImageElement>('.pf__big img')?.src).toBe(
      'https://files.example/p.jpg',
    );
    const back = Array.from(el().querySelectorAll('button')).find((b) =>
      b.textContent?.includes('Use my initials'),
    )!;
    reloadMe.mockImplementation(async () => meState.set(me()));
    back.click();
    await settle();
    expect(clear).toHaveBeenCalled();
    expect(el().querySelector('.pf__initials')).not.toBeNull();
  });
});
