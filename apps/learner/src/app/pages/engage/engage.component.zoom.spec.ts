import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { provideRouter } from '@angular/router';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ASSURANCE_ENV, ForgeSession } from '@assurance/auth';
import { GamificationAdminApi } from '@assurance/lms-core';
import { sessionState } from './engage-session.fixtures';
import { EngageComponent } from './engage.component';
import { CLASSROOM_ROOM_FACTORY, type Classroom } from './engage.service';
import { ZOOM_SDK_LOADER } from './session-zoom.component';

const api = 'https://api.example.com/api/engage';
const room: Classroom = {
  id: 'room-1',
  title: 'Week 5 lab day',
  createdBy: 'teacher',
  createdAt: '2026-11-21T00:00:00Z',
  maxParticipants: 21,
};

describe('EngageComponent video provider', () => {
  let http: HttpTestingController;
  let fixture: ComponentFixture<EngageComponent>;
  const makeRoom = jest.fn();
  const client = {
    init: jest.fn().mockResolvedValue(''),
    join: jest.fn().mockResolvedValue(''),
    leaveMeeting: jest.fn().mockResolvedValue(''),
  };
  const sdk = { createClient: jest.fn(() => client), destroyClient: jest.fn() };
  const loader = jest.fn(async () => sdk);

  const el = () => fixture.nativeElement as HTMLElement;
  const button = (text: string) =>
    Array.from(el().querySelectorAll('button')).find((b) => b.textContent?.trim() === text);

  async function settle(): Promise<void> {
    for (let i = 0; i < 5; i++) {
      fixture.detectChanges();
      await fixture.whenStable();
      await Promise.resolve();
    }
    fixture.detectChanges();
  }

  /** Open the page and press Join; the server answers the join with `reply`. */
  async function joinWith(reply: object): Promise<void> {
    fixture = TestBed.createComponent(EngageComponent);
    fixture.detectChanges();
    http.expectOne(`${api}/classrooms`).flush([room]);
    await settle();
    button('Join Week 5 lab day')?.click();
    http.expectOne(`${api}/classrooms/room-1/join`).flush(reply);
    await settle();
  }

  beforeEach(async () => {
    jest.clearAllMocks();
    await TestBed.configureTestingModule({
      imports: [EngageComponent],
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: ASSURANCE_ENV, useValue: { apiBaseUrl: 'https://api.example.com' } },
        { provide: ForgeSession, useValue: { canAuthor: signal(false) } },
        { provide: GamificationAdminApi, useValue: { cohorts: jest.fn() } },
        { provide: CLASSROOM_ROOM_FACTORY, useValue: makeRoom },
        { provide: ZOOM_SDK_LOADER, useValue: loader },
      ],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    fixture.destroy();
    http.verify();
  });

  it('on Zoom, joins without LiveKit and waits for the session to start', async () => {
    await joinWith({ provider: 'zoom', canScreenShare: false, sessionId: null });
    expect(makeRoom).not.toHaveBeenCalled();
    expect(el().querySelector('.bar h2')?.textContent).toContain('Week 5 lab day');
    expect(el().textContent).toContain('Video on Zoom');
    expect(el().textContent).toContain('opens here on Zoom when the instructor starts');
    // Zoom owns the microphone, camera and screen share.
    expect(button('Enable microphone')).toBeUndefined();
    expect(button('Enable camera')).toBeUndefined();
    expect(el().querySelector('assurance-session-zoom')).toBeNull();
    expect(loader).not.toHaveBeenCalled();
  });

  it('embeds the Zoom meeting once the session state says zoom, keeping Forge controls', async () => {
    await joinWith({ provider: 'zoom', canScreenShare: false, sessionId: 'session-1' });
    http
      .expectOne(`${api}/sessions/session-1/state`)
      .flush(sessionState({ provider: 'zoom', activity: null }));
    http.expectOne(`${api}/sessions/session-1/heartbeat`).flush(null);
    await settle();
    expect(el().querySelector('assurance-session-zoom')).not.toBeNull();
    http.expectOne(`${api}/sessions/session-1/zoom`).flush({
      sdkKey: 'k',
      signature: 's',
      meetingNumber: '81234567890',
      passcode: 'p',
      joinUrl: '',
      userName: 'Ann',
      userEmail: '',
      role: 0,
    });
    await settle();
    expect(loader).toHaveBeenCalledTimes(1);
    expect(client.join).toHaveBeenCalledWith(
      expect.objectContaining({ meetingNumber: '81234567890', password: 'p' }),
    );
    expect(button('Raise hand')).toBeDefined();
    expect(el().textContent).toContain('Block 2 of 4');
  });

  it('removes the meeting when the session ends', async () => {
    await joinWith({ provider: 'zoom', canScreenShare: false, sessionId: 'session-1' });
    http
      .expectOne(`${api}/sessions/session-1/state`)
      .flush(sessionState({ provider: 'zoom', status: 'ended' }));
    http.expectOne(`${api}/sessions/session-1/heartbeat`).flush(null);
    await settle();
    // An ended session opens the debrief heat map.
    http.expectOne(`${api}/sessions/session-1/heatmap`).flush({ activities: [], crews: [] });
    await settle();
    expect(el().querySelector('assurance-session-zoom')).toBeNull();
    expect(el().textContent).toContain('its Zoom meeting with it');
  });

  it('on LiveKit, keeps the LiveKit room and never loads the Zoom SDK', async () => {
    const livekit = {
      connect: jest.fn().mockResolvedValue(undefined),
      disconnect: jest.fn().mockResolvedValue(undefined),
      removeAllListeners: jest.fn(),
      on: jest.fn(function (this: unknown) {
        return this;
      }),
      localParticipant: {
        identity: 'me',
        name: 'Me',
        isMicrophoneEnabled: false,
        isCameraEnabled: false,
        isScreenShareEnabled: false,
        getTrackPublication: () => undefined,
        permissions: undefined,
      },
      remoteParticipants: new Map(),
      state: 'connected',
      canPlaybackAudio: true,
    };
    makeRoom.mockReturnValue(livekit);
    await joinWith({
      provider: 'livekit',
      serverUrl: 'wss://media.example.com',
      token: 't',
      canScreenShare: false,
      sessionId: null,
    });
    expect(livekit.connect).toHaveBeenCalledWith('wss://media.example.com', 't');
    expect(button('Enable microphone')).toBeDefined();
    expect(el().textContent).toContain('1 in room');
    expect(el().querySelector('assurance-session-zoom')).toBeNull();
    expect(loader).not.toHaveBeenCalled();
  });
});
