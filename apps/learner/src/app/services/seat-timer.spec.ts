import type { DestroyRef } from '@angular/core';
import type { LearningApi } from '@assurance/lms-core';
import { SEAT_BEAT_MS, SeatTimer } from './seat-timer';

describe('SeatTimer', () => {
  let clock: number;
  let sent: [string, number][];
  let destroy: () => void;
  let timer: SeatTimer;

  const setVisibility = (state: 'visible' | 'hidden') => {
    Object.defineProperty(document, 'visibilityState', { value: state, configurable: true });
    document.dispatchEvent(new Event('visibilitychange'));
  };

  beforeEach(() => {
    jest.useFakeTimers();
    clock = 0;
    sent = [];
    setVisibility('visible');
    const api = {
      seatTime: (id: string, s: number) => {
        sent.push([id, s]);
        return Promise.resolve({ secondsSpent: s });
      },
    } as unknown as LearningApi;
    const ref = { onDestroy: (fn: () => void) => (destroy = fn) } as unknown as DestroyRef;
    timer = new SeatTimer(api, ref, () => clock);
  });

  afterEach(() => {
    destroy();
    jest.useRealTimers();
  });

  it('reports visible seconds every beat', () => {
    timer.start('l1');
    clock = SEAT_BEAT_MS;
    jest.advanceTimersByTime(SEAT_BEAT_MS);
    expect(sent).toEqual([['l1', 30]]);
  });

  it('does not count time while the page is hidden', () => {
    timer.start('l1');
    clock = 10_000;
    setVisibility('hidden'); // flushes the 10 visible seconds
    clock = 500_000;
    setVisibility('visible');
    clock = 505_000;
    timer.stop();
    expect(sent).toEqual([
      ['l1', 10],
      ['l1', 5],
    ]);
  });

  it('reports the old lesson before timing a new one', () => {
    timer.start('l1');
    clock = 12_400;
    timer.start('l2');
    clock = 20_400;
    timer.stop();
    expect(sent).toEqual([
      ['l1', 12],
      ['l2', 8],
    ]);
  });
});
