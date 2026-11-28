import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ASSURANCE_ENV } from '@assurance/auth';
import type { ZoomJoin } from './engage-session.model';
import { SessionZoomComponent, ZOOM_SDK_LOADER, type ZoomSdk } from './session-zoom.component';

const url = 'https://api.example.com/api/engage/sessions/session-1/zoom';

function zoomJoin(over: Partial<ZoomJoin> = {}): ZoomJoin {
  return {
    sdkKey: 'sdk-key',
    signature: 'signed.jwt.value',
    meetingNumber: '81234567890',
    passcode: 'Ab3dE5gH9k',
    joinUrl: 'https://us06web.zoom.us/j/81234567890?pwd=x',
    userName: 'Ann',
    userEmail: 'ann@example.com',
    role: 0,
    ...over,
  };
}

/** A stand-in for `@zoom/meetingsdk/embedded`: nothing real is loaded in tests. */
function fakeZoomSdk() {
  const client = {
    init: jest.fn().mockResolvedValue(''),
    join: jest.fn().mockResolvedValue(''),
    leaveMeeting: jest.fn().mockResolvedValue(''),
  };
  const sdk = { createClient: jest.fn(() => client), destroyClient: jest.fn() };
  return { sdk, client, loader: jest.fn(async () => sdk as unknown as ZoomSdk) };
}

describe('SessionZoomComponent', () => {
  let http: HttpTestingController;
  let fixture: ComponentFixture<SessionZoomComponent>;
  let zoom: ReturnType<typeof fakeZoomSdk>;
  const el = () => fixture.nativeElement as HTMLElement;

  async function settle(): Promise<void> {
    for (let i = 0; i < 5; i++) {
      await Promise.resolve();
      await fixture.whenStable();
    }
    fixture.detectChanges();
  }

  async function mount(): Promise<void> {
    fixture = TestBed.createComponent(SessionZoomComponent);
    fixture.componentRef.setInput('sessionId', 'session-1');
    fixture.detectChanges();
  }

  beforeEach(async () => {
    zoom = fakeZoomSdk();
    await TestBed.configureTestingModule({
      imports: [SessionZoomComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: ASSURANCE_ENV, useValue: { apiBaseUrl: 'https://api.example.com' } },
        { provide: ZOOM_SDK_LOADER, useValue: zoom.loader },
      ],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('loads the SDK only after the join payload and joins a learner without a ZAK', async () => {
    await mount();
    expect(el().textContent).toContain('Loading Zoom');
    expect(zoom.loader).not.toHaveBeenCalled();
    http.expectOne(url).flush(zoomJoin());
    await settle();
    expect(zoom.loader).toHaveBeenCalledTimes(1);
    expect(zoom.client.init).toHaveBeenCalledWith(
      expect.objectContaining({ zoomAppRoot: el().querySelector('.zoom-root'), language: 'en-US' }),
    );
    expect(zoom.client.join).toHaveBeenCalledWith({
      signature: 'signed.jwt.value',
      meetingNumber: '81234567890',
      password: 'Ab3dE5gH9k',
      userName: 'Ann',
      userEmail: 'ann@example.com',
    });
    expect(el().querySelector('[role="alert"]')).toBeNull();
    expect(el().textContent).not.toContain('Joining');
  });

  it('joins the host with the ZAK', async () => {
    await mount();
    http.expectOne(url).flush(zoomJoin({ role: 1, zak: 'host-zak', userName: 'Teacher' }));
    await settle();
    expect(zoom.client.join).toHaveBeenCalledWith(expect.objectContaining({ zak: 'host-zak' }));
  });

  it('shows the reason and an Open in Zoom link when the embedded join fails', async () => {
    zoom.client.join.mockRejectedValue({ type: 'JOIN_MEETING_FAILED', reason: 'Passcode wrong' });
    jest.spyOn(console, 'error').mockImplementation(() => undefined);
    await mount();
    http.expectOne(url).flush(zoomJoin());
    await settle();
    const alert = el().querySelector('[role="alert"]');
    expect(alert?.textContent).toContain('Passcode wrong');
    const link = alert?.querySelector('a');
    expect(link?.textContent?.trim()).toBe('Open in Zoom');
    expect(link?.getAttribute('href')).toBe('https://us06web.zoom.us/j/81234567890?pwd=x');
    expect(link?.getAttribute('rel')).toBe('noopener');
  });

  it('falls back to the Zoom web client link when no join URL was stored', async () => {
    zoom.loader.mockRejectedValue(new Error('chunk failed'));
    jest.spyOn(console, 'error').mockImplementation(() => undefined);
    await mount();
    http.expectOne(url).flush(zoomJoin({ joinUrl: '' }));
    await settle();
    expect(el().querySelector('[role="alert"] a')?.getAttribute('href')).toBe(
      'https://zoom.us/wc/join/81234567890',
    );
  });

  it("shows the server's reason when the payload is refused, with no link", async () => {
    jest.spyOn(console, 'error').mockImplementation(() => undefined);
    await mount();
    http
      .expectOne(url)
      .flush({ detail: 'This session has ended.' }, { status: 409, statusText: 'Conflict' });
    await settle();
    expect(el().querySelector('[role="alert"]')?.textContent).toContain('This session has ended.');
    expect(el().querySelector('[role="alert"] a')).toBeNull();
    expect(zoom.loader).not.toHaveBeenCalled();
  });

  it('leaves the meeting and destroys the client when it goes away', async () => {
    await mount();
    http.expectOne(url).flush(zoomJoin());
    await settle();
    fixture.destroy();
    await Promise.resolve();
    await Promise.resolve();
    expect(zoom.client.leaveMeeting).toHaveBeenCalled();
    expect(zoom.sdk.destroyClient).toHaveBeenCalled();
  });
});
