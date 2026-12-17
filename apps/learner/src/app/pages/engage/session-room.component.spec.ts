import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { T0, sessionState } from './engage-session.fixtures';
import type { RoomPerson, RoomState, SessionState } from './engage-session.model';
import { EngageSessionStore } from './engage-session.store';
import { SessionRoomComponent } from './session-room.component';

function roomState(over: Partial<RoomState> = {}): RoomState {
  return {
    micPolicy: 'open',
    cameraPolicy: 'allowed',
    screenPolicy: 'trainers_only',
    locked: false,
    lobby: false,
    eyesUp: false,
    timer: null,
    spotlight: null,
    calledOn: null,
    ...over,
  };
}

function person(over: Partial<RoomPerson> = {}): RoomPerson {
  return {
    memberId: 'ann',
    name: 'Ann',
    role: 'learner',
    present: true,
    handRaised: false,
    sources: ['camera', 'microphone'],
    overrides: { mic: null, camera: null, screen: null },
    ...over,
  };
}

describe('SessionRoomComponent', () => {
  let fixture: ComponentFixture<SessionRoomComponent>;
  const state = signal<SessionState | null>(null);
  const store = {
    state,
    busy: signal(false),
    now: signal(T0),
    control: jest.fn(async () => true),
    moderate: jest.fn(async () => true),
  };

  const el = () => fixture.nativeElement as HTMLElement;
  const button = (text: string) =>
    Array.from(el().querySelectorAll('button')).find(
      (b) => b.textContent?.trim() === text || b.getAttribute('aria-label') === text,
    );

  async function create(over: Partial<SessionState> = {}, isHost = true): Promise<void> {
    state.set(
      sessionState({
        me: { isHost, handRaised: false, removed: false, canRun: true, role: 'host' },
        room: roomState(),
        people: [person()],
        lobby: [],
        ...over,
      }),
    );
    fixture = TestBed.createComponent(SessionRoomComponent);
    fixture.detectChanges();
    await fixture.whenStable();
  }

  beforeEach(() => {
    jest.clearAllMocks();
    TestBed.configureTestingModule({
      imports: [SessionRoomComponent],
      providers: [{ provide: EngageSessionStore, useValue: store }],
    });
  });

  it('shows the class rules as pressed buttons and changes one rule at a time', async () => {
    await create({ room: roomState({ micPolicy: 'hands_only' }) });
    expect(button('Hands only')?.getAttribute('aria-pressed')).toBe('true');
    expect(button('Open')?.getAttribute('aria-pressed')).toBe('false');
    button('Off')?.click();
    expect(store.control).toHaveBeenCalledWith({ action: 'policy', micPolicy: 'off' });
    button('Everyone')?.click();
    expect(store.control).toHaveBeenLastCalledWith({ action: 'policy', screenPolicy: 'everyone' });
  });

  it('mutes everyone, locks, and turns the lobby on', async () => {
    await create();
    button('Mute everyone')?.click();
    button('Lock class')?.click();
    button('Turn lobby on')?.click();
    expect(store.control.mock.calls).toEqual([
      [{ action: 'mute_all' }],
      [{ action: 'lock' }],
      [{ action: 'lobby_on' }],
    ]);
  });

  it('lets people in from the lobby or turns them away', async () => {
    await create({
      room: roomState({ lobby: true }),
      lobby: [{ memberId: 'late', name: 'Late Larry', waitingSince: '2026-11-21T18:00:00Z' }],
    });
    button('Let Late Larry in')?.click();
    button('Turn Late Larry away')?.click();
    expect(store.moderate.mock.calls).toEqual([
      ['late', 'admit'],
      ['late', 'deny'],
    ]);
  });

  it('flips a right as an exception, and drops the exception when it matches the class', async () => {
    await create({
      people: [
        person({ sources: ['camera'], overrides: { mic: false, camera: null, screen: null } }),
      ],
    });
    // Mic is blocked just for Ann; turning it back on matches the open class rule.
    button('Mic is off for Ann. Allow it.')?.click();
    expect(store.moderate).toHaveBeenLastCalledWith('ann', 'set_rights', { mic: 'class' });
    // Sharing is trainers only, so letting Ann share is an exception.
    button('Share is off for Ann. Allow it.')?.click();
    expect(store.moderate).toHaveBeenLastCalledWith('ann', 'set_rights', { screen: 'allow' });
    button('Camera is on for Ann. Block it.')?.click();
    expect(store.moderate).toHaveBeenLastCalledWith('ann', 'set_rights', { camera: 'block' });
  });

  it('calls on and spotlights people, and shows who has the floor', async () => {
    await create({ room: roomState({ calledOn: { memberId: 'ann', name: 'Ann' } }) });
    expect(el().textContent).toContain('On the floor');
    button('Give Ann the floor')?.click();
    button('Spotlight Ann')?.click();
    button('Thank Ann (end their turn)')?.click();
    expect(store.control.mock.calls).toEqual([
      [{ action: 'call_on', memberId: 'ann' }],
      [{ action: 'spotlight', memberId: 'ann' }],
      [{ action: 'clear_call_on' }],
    ]);
  });

  it('only the host sees the role picker', async () => {
    await create({}, false);
    expect(el().querySelector('select')).toBeNull();
    fixture.destroy();
    await create({}, true);
    const select = el().querySelector('select') as HTMLSelectElement;
    select.value = 'cohost';
    select.dispatchEvent(new Event('change'));
    expect(store.moderate).toHaveBeenCalledWith('ann', 'set_role', { role: 'cohost' });
  });

  it('runs a class timer and shows the time left', async () => {
    await create();
    button('Start a 2 minute timer')?.click();
    expect(store.control).toHaveBeenCalledWith({ action: 'timer', seconds: 120 });
    fixture.destroy();
    await create({
      room: roomState({ timer: { endsAt: new Date(T0 + 90_000).toISOString(), label: 'Hunt' } }),
    });
    expect(el().querySelector('[role="timer"]')?.textContent?.trim()).toBe('Hunt 1:30');
    button('Stop timer')?.click();
    expect(store.control).toHaveBeenLastCalledWith({ action: 'clear_timer' });
  });

  it('on Zoom, leaves media rules to Zoom but keeps the rest', async () => {
    await create({ provider: 'zoom' });
    expect(button('Mute everyone')).toBeUndefined();
    expect(button('Eyes up')).toBeDefined();
    expect(el().textContent).toContain("use Zoom's own controls");
  });
});
