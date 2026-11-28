import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { ArcadeApi } from '@assurance/lms-core';
import { ArcadeSettingsComponent } from './arcade-settings.component';

describe('ArcadeSettingsComponent', () => {
  let fixture: ComponentFixture<ArcadeSettingsComponent>;
  const api = { settings: jest.fn(), saveSettings: jest.fn() };
  const el = () => fixture.nativeElement as HTMLElement;

  async function settle(): Promise<void> {
    await new Promise((resolve) => setTimeout(resolve));
    await fixture.whenStable();
    fixture.detectChanges();
  }

  beforeEach(async () => {
    jest.resetAllMocks();
    api.settings.mockResolvedValue({
      league: false,
      individuals: false,
      showName: false,
      alias: '',
    });
    await TestBed.configureTestingModule({
      imports: [ArcadeSettingsComponent],
      providers: [{ provide: ArcadeApi, useValue: api }],
    }).compileComponents();
    fixture = TestBed.createComponent(ArcadeSettingsComponent);
    fixture.detectChanges();
    await settle();
  });

  it('starts with everything off and saves the choices', async () => {
    const boxes = el().querySelectorAll<HTMLInputElement>('input[type="checkbox"]');
    expect(Array.from(boxes).map((b) => b.checked)).toEqual([false, false, false]);
    boxes[0].click();
    boxes[1].click();
    await settle();
    api.saveSettings.mockImplementation(async (s) => s);
    el().querySelector('form')!.dispatchEvent(new Event('submit'));
    await settle();
    expect(api.saveSettings).toHaveBeenCalledWith({
      league: true,
      individuals: true,
      showName: false,
      alias: '',
    });
    expect(el().textContent).toContain('Saved.');
  });

  it('shows why an alias was refused', async () => {
    // An async throw (not Promise.reject) so the rejection is handled where it is created.
    api.saveSettings.mockImplementation(async () => {
      throw new HttpErrorResponse({
        status: 400,
        error: { handle: ['Leave your name and your employer out of your handle.'] },
      });
    });
    el().querySelector('form')!.dispatchEvent(new Event('submit'));
    await settle();
    expect(el().querySelector('[role="alert"]')?.textContent).toContain('Alias: Leave your name');
  });
});
