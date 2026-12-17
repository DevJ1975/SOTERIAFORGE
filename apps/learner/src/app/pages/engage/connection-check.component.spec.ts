import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { ASSURANCE_ENV } from '@assurance/auth';
import { type CheckInfo, CheckStatus } from 'livekit-client';
import {
  ConnectionCheckComponent,
  DEVICE_CHECK_FACTORY,
  type DeviceCheck,
} from './connection-check.component';

const API = 'https://api.example.com/api/engage/connection-check';

function info(status: CheckStatus, warning = false): CheckInfo {
  return {
    name: 'check',
    description: 'check',
    status,
    logs: warning ? [{ level: 'warning', message: 'TURN/TLS is unavailable.' }] : [],
  };
}

/** A fake LiveKit ConnectionCheck where each step's outcome is set per test. */
function fakeCheck(overrides: Partial<Record<keyof DeviceCheck, CheckInfo>> = {}): DeviceCheck {
  const ok = info(CheckStatus.SUCCESS);
  const step = (name: keyof DeviceCheck) => jest.fn(async () => overrides[name] ?? ok);
  return {
    checkWebsocket: step('checkWebsocket'),
    checkWebRTC: step('checkWebRTC'),
    checkTURN: step('checkTURN'),
    checkPublishAudio: step('checkPublishAudio'),
    checkPublishVideo: step('checkPublishVideo'),
    checkConnectionProtocol: step('checkConnectionProtocol'),
  };
}

describe('ConnectionCheckComponent', () => {
  let fixture: ComponentFixture<ConnectionCheckComponent>;
  let http: HttpTestingController;
  let check: DeviceCheck;
  const factory = jest.fn<DeviceCheck, [string, string]>(() => check);

  const el = () => fixture.nativeElement as HTMLElement;
  const verdict = () => el().querySelector('.verdict')?.getAttribute('data-verdict');
  const stateOf = (label: string) =>
    Array.from(el().querySelectorAll('.steps li'))
      .find((li) => li.textContent?.includes(label))
      ?.getAttribute('data-state');

  beforeEach(() => {
    factory.mockClear();
    check = fakeCheck();
    TestBed.configureTestingModule({
      imports: [ConnectionCheckComponent],
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: ASSURANCE_ENV, useValue: { apiBaseUrl: 'https://api.example.com' } },
        { provide: DEVICE_CHECK_FACTORY, useValue: factory },
      ],
    });
    fixture = TestBed.createComponent(ConnectionCheckComponent);
    http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  async function runWith(answer: object): Promise<void> {
    const running = fixture.componentInstance.run();
    http.expectOne({ method: 'POST', url: API }).flush(answer);
    await running;
    fixture.detectChanges();
  }

  const livekit = { provider: 'livekit', serverUrl: 'wss://video.example.com', token: 't' };

  it('starts idle and does nothing until asked', () => {
    expect(verdict()).toBe('idle');
    expect(el().textContent).toContain('Start the check');
    expect(factory).not.toHaveBeenCalled();
  });

  it('says the device is ready when every step works', async () => {
    await runWith(livekit);
    expect(factory).toHaveBeenCalledWith('wss://video.example.com', 't');
    expect(verdict()).toBe('ready');
    expect(el().textContent).toContain('This device is ready for live classes.');
    expect(stateOf('Microphone')).toBe('ok');
  });

  it('is still usable on locked-down Wi-Fi when only the 443 relay gets through', async () => {
    check = fakeCheck({ checkWebRTC: info(CheckStatus.FAILED) });
    await runWith(livekit);
    expect(stateOf('Connect live video')).toBe('warn');
    expect(stateOf('Backup route')).toBe('ok');
    expect(verdict()).toBe('limited');
  });

  it('is blocked when neither the direct route nor the relay connects', async () => {
    check = fakeCheck({
      checkWebRTC: info(CheckStatus.FAILED),
      checkTURN: info(CheckStatus.FAILED),
    });
    await runWith(livekit);
    expect(verdict()).toBe('blocked');
    expect(el().textContent).toContain('Show this page to your IT team.');
  });

  it('is blocked without a microphone but only warns about the camera', async () => {
    check = fakeCheck({ checkPublishVideo: info(CheckStatus.FAILED) });
    await runWith(livekit);
    expect(stateOf('Camera')).toBe('warn');
    expect(verdict()).toBe('limited');

    check = fakeCheck({ checkPublishAudio: info(CheckStatus.FAILED) });
    await runWith(livekit);
    expect(stateOf('Microphone')).toBe('fail');
    expect(verdict()).toBe('blocked');
  });

  it('shows a LiveKit warning (e.g. no TURN/TLS) as needing attention', async () => {
    check = fakeCheck({ checkTURN: info(CheckStatus.SUCCESS, true) });
    await runWith(livekit);
    expect(stateOf('Backup route')).toBe('warn');
  });

  it('skips the rest when the class server cannot be reached', async () => {
    check = fakeCheck({ checkWebsocket: info(CheckStatus.FAILED) });
    await runWith(livekit);
    expect(check.checkWebRTC).not.toHaveBeenCalled();
    expect(verdict()).toBe('blocked');
  });

  it('explains when Forge itself cannot be reached', async () => {
    const running = fixture.componentInstance.run();
    http
      .expectOne(API)
      .flush({ detail: 'Video classrooms are unavailable.' }, { status: 503, statusText: 'x' });
    await running;
    fixture.detectChanges();
    expect(verdict()).toBe('blocked');
    expect(el().querySelector('[role="alert"]')?.textContent).toContain(
      'Video classrooms are unavailable.',
    );
    expect(factory).not.toHaveBeenCalled();
  });

  it('has nothing to check for companies on Zoom', async () => {
    await runWith({ provider: 'zoom' });
    expect(verdict()).toBe('zoom');
    expect(factory).not.toHaveBeenCalled();
    expect(el().querySelector('.steps')).toBeNull();
  });

  it('copies a plain-text report for IT with every step and its logs', async () => {
    const writeText = jest.fn<Promise<void>, [string]>(async () => undefined);
    Object.assign(navigator, { clipboard: { writeText } });
    check = fakeCheck({ checkTURN: info(CheckStatus.SUCCESS, true) });
    await runWith(livekit);
    await fixture.componentInstance.copyForIt();
    const text = writeText.mock.calls[0][0];
    expect(text).toContain('Forge live class device check');
    expect(text).toContain('Backup route (port 443): needs attention');
    expect(text).toContain('warning: TURN/TLS is unavailable.');
  });
});
