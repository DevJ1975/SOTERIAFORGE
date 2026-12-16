import { TestBed } from '@angular/core/testing';
import { SF_AVATAR_REACTION_MS, SfAvatarFx, reactionForAward } from './sf-avatar-fx.service';

describe('SfAvatarFx', () => {
  beforeEach(() => jest.useFakeTimers());
  afterEach(() => jest.useRealTimers());

  it('plays a reaction, then clears it', () => {
    const fx = TestBed.inject(SfAvatarFx);
    fx.celebrate('level');
    expect(fx.reaction()).toBeNull(); // cleared for a tick so the CSS animation restarts
    jest.advanceTimersByTime(20);
    expect(fx.reaction()).toBe('level');
    jest.advanceTimersByTime(SF_AVATAR_REACTION_MS);
    expect(fx.reaction()).toBeNull();
  });

  it('restarts when a second reaction comes in mid-play', () => {
    const fx = TestBed.inject(SfAvatarFx);
    fx.celebrate('lesson');
    jest.advanceTimersByTime(20 + SF_AVATAR_REACTION_MS - 100);
    fx.celebrate('badge');
    jest.advanceTimersByTime(20);
    expect(fx.reaction()).toBe('badge');
    jest.advanceTimersByTime(SF_AVATAR_REACTION_MS - 100);
    expect(fx.reaction()).toBe('badge'); // the first timer no longer clears it
  });
});

describe('reactionForAward', () => {
  it('picks the biggest moment', () => {
    expect(reactionForAward({ leveledUp: true, badges: [1], courseCompleted: true })).toBe('level');
    expect(reactionForAward({ badges: [1], courseCompleted: true })).toBe('badge');
    expect(reactionForAward({ badges: [], courseCompleted: true })).toBe('course');
    expect(reactionForAward({})).toBe('lesson');
  });
});
