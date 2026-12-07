import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { AuthService } from './auth.service';
import { IdleSignOutService } from './idle-sign-out';

describe('IdleSignOutService', () => {
  const auth = { isAuthenticated: jest.fn(), signOutUser: jest.fn() };

  beforeEach(() => {
    jest.useFakeTimers();
    localStorage.clear();
    auth.isAuthenticated.mockReturnValue(true);
    auth.signOutUser.mockReset().mockResolvedValue(undefined);
    TestBed.configureTestingModule({
      providers: [provideRouter([]), { provide: AuthService, useValue: auth }],
    });
  });

  afterEach(() => jest.useRealTimers());

  it('signs out after the idle limit, not before', async () => {
    const nav = jest.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const idle = TestBed.inject(IdleSignOutService);
    idle.start(60_000);
    const started = Date.now();

    expect(await idle.check(started + 30_000)).toBe(false);
    expect(auth.signOutUser).not.toHaveBeenCalled();

    expect(await idle.check(started + 61_000)).toBe(true);
    expect(auth.signOutUser).toHaveBeenCalled();
    expect(nav).toHaveBeenCalledWith(['/login'], { queryParams: { reason: 'idle' } });
  });

  it('counts activity from other tabs', async () => {
    const idle = TestBed.inject(IdleSignOutService);
    idle.start(60_000);
    const later = Date.now() + 50_000;
    localStorage.setItem('forge.lastActivity', String(later));
    expect(await idle.check(later + 30_000)).toBe(false);
  });

  it('does nothing when signed out', async () => {
    auth.isAuthenticated.mockReturnValue(false);
    const idle = TestBed.inject(IdleSignOutService);
    idle.start(1);
    expect(await idle.check(Date.now() + 10_000)).toBe(false);
  });
});
