import { TestBed } from '@angular/core/testing';
import {
  SF_INTRO_SEEN_KEY,
  SfIntroSplashComponent,
  shouldPlayIntro,
} from './sf-intro-splash.component';

const store = (seen: boolean) => ({ getItem: () => (seen ? '1' : null) });
const base = {
  frequency: 'session' as const,
  search: '',
  userAgent: 'Mozilla/5.0 (iPhone) Safari',
  webdriver: false,
  session: store(false),
  local: store(false),
};

describe('shouldPlayIntro', () => {
  it('plays on a fresh session', () => {
    expect(shouldPlayIntro(base)).toBe(true);
  });

  it('plays once per session', () => {
    expect(shouldPlayIntro({ ...base, session: store(true) })).toBe(false);
  });

  it("'once' skips returning visitors, 'session' does not", () => {
    expect(shouldPlayIntro({ ...base, frequency: 'once', local: store(true) })).toBe(false);
    expect(shouldPlayIntro({ ...base, local: store(true) })).toBe(true);
  });

  it('skips automated browsers and crawlers', () => {
    expect(shouldPlayIntro({ ...base, webdriver: true })).toBe(false);
    expect(shouldPlayIntro({ ...base, userAgent: 'Googlebot/2.1' })).toBe(false);
    expect(shouldPlayIntro({ ...base, userAgent: 'Chrome-Lighthouse' })).toBe(false);
  });

  it('?intro=1 forces it and ?intro=0 turns it off', () => {
    expect(
      shouldPlayIntro({ ...base, webdriver: true, session: store(true), search: '?intro=1' }),
    ).toBe(true);
    expect(shouldPlayIntro({ ...base, search: '?intro=0' })).toBe(false);
  });

  it('plays when storage throws', () => {
    const broken = {
      getItem: () => {
        throw new Error('blocked');
      },
    };
    expect(shouldPlayIntro({ ...base, session: broken, local: broken })).toBe(true);
  });
});

describe('SfIntroSplashComponent', () => {
  afterEach(() => {
    sessionStorage.clear();
    localStorage.clear();
  });

  it('renders nothing when the intro was already seen this session', async () => {
    sessionStorage.setItem(SF_INTRO_SEEN_KEY, '1');
    const fixture = TestBed.createComponent(SfIntroSplashComponent);
    fixture.detectChanges();
    await fixture.whenStable();
    expect(fixture.nativeElement.querySelector('.sf-intro')).toBeNull();
  });
});
