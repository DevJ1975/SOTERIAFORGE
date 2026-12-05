import { TestBed, ComponentFixture } from '@angular/core/testing';
import { Cmi5LauncherComponent, sameContent } from './cmi5-launcher.component';
import { buildLaunchUrl } from './cmi5';

describe('Cmi5LauncherComponent', () => {
  let fixture: ComponentFixture<Cmi5LauncherComponent>;

  const AU_URL = 'https://content.example.com/au/index.html';
  const ENDPOINT = 'https://lrs.example.com/xapi/';
  const FETCH = 'https://api.example.com/auth/token?session=test';
  const ACTOR = JSON.stringify({
    objectType: 'Agent',
    account: { homePage: 'https://soteriaforge.com', name: 'uid-test' },
  });
  const REGISTRATION = 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee';
  const ACTIVITY_ID = 'https://soteriaforge.com/activities/module-test';

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [Cmi5LauncherComponent],
    }).compileComponents();

    fixture = TestBed.createComponent(Cmi5LauncherComponent);
    fixture.componentRef.setInput('auUrl', AU_URL);
    fixture.componentRef.setInput('endpoint', ENDPOINT);
    fixture.componentRef.setInput('fetch', FETCH);
    fixture.componentRef.setInput('actor', ACTOR);
    fixture.componentRef.setInput('registration', REGISTRATION);
    fixture.componentRef.setInput('activityId', ACTIVITY_ID);
  });

  it('creates the component', () => {
    expect(fixture.componentInstance).toBeTruthy();
  });

  it('invokes buildLaunchUrl logic — the launch URL contains all cmi5 params', () => {
    const expectedUrl = buildLaunchUrl(AU_URL, {
      endpoint: ENDPOINT,
      fetch: FETCH,
      actor: ACTOR,
      registration: REGISTRATION,
      activityId: ACTIVITY_ID,
    });

    const parsedExpected = new URL(expectedUrl);
    // Verify buildLaunchUrl encodes all five params correctly.
    expect(parsedExpected.searchParams.get('endpoint')).toBe(ENDPOINT);
    expect(parsedExpected.searchParams.get('fetch')).toBe(FETCH);
    expect(parsedExpected.searchParams.get('actor')).toBe(ACTOR);
    expect(parsedExpected.searchParams.get('registration')).toBe(REGISTRATION);
    expect(parsedExpected.searchParams.get('activityId')).toBe(ACTIVITY_ID);
  });

  it('accepts default empty-string values for optional cmi5 params', () => {
    fixture.componentRef.setInput('endpoint', '');
    fixture.componentRef.setInput('fetch', '');
    fixture.detectChanges();
    expect(fixture.componentInstance.endpoint()).toBe('');
    expect(fixture.componentInstance.fetch()).toBe('');
  });

  it('reflects the auUrl signal input', () => {
    expect(fixture.componentInstance.auUrl()).toBe(AU_URL);
  });

  describe('relaunch in place', () => {
    const frame = (): HTMLIFrameElement =>
      (fixture.nativeElement as HTMLElement).querySelector('iframe') as HTMLIFrameElement;
    const ready = (source: Window | null): void => {
      window.dispatchEvent(
        new MessageEvent('message', {
          data: { type: 'forge:ready', payload: { relaunch: true } },
          source,
        }),
      );
    };

    beforeEach(() => {
      fixture.componentRef.setInput('auUrl', `${AU_URL}?run=m03`);
      fixture.detectChanges();
    });

    it('posts a new launch of the same content to a frame that can take it, without reloading', () => {
      const loaded = frame().src;
      const target = frame().contentWindow as Window;
      const post = jest.spyOn(target, 'postMessage').mockImplementation(() => undefined);
      ready(target);
      fixture.componentRef.setInput('fetch', 'https://api.example.com/auth/token?session=next');
      fixture.detectChanges();
      expect(frame().src).toBe(loaded);
      expect(post).toHaveBeenCalledTimes(1);
      const [message, origin] = post.mock.calls[0] as unknown as [
        { type: string; url: string },
        string,
      ];
      expect(message.type).toBe('forge:relaunch');
      expect(new URL(message.url).searchParams.get('fetch')).toBe(
        'https://api.example.com/auth/token?session=next',
      );
      expect(origin).toBe('https://content.example.com');
    });

    it('reloads content that never said it can relaunch, or a different run', () => {
      const loaded = frame().src;
      fixture.componentRef.setInput('fetch', 'https://api.example.com/auth/token?session=next');
      fixture.detectChanges();
      expect(frame().src).not.toBe(loaded);

      ready(frame().contentWindow);
      const before = frame().src;
      fixture.componentRef.setInput('auUrl', `${AU_URL}?run=m04`);
      fixture.detectChanges();
      expect(frame().src).not.toBe(before);
      expect(new URL(frame().src).searchParams.get('run')).toBe('m04');
    });

    it('ignores a ready message from any other window', () => {
      const loaded = frame().src;
      ready(window);
      fixture.componentRef.setInput('fetch', 'https://api.example.com/auth/token?session=next');
      fixture.detectChanges();
      expect(frame().src).not.toBe(loaded);
    });

    it('treats only the same page and run as the same content', () => {
      const a = 'https://g.example.com/f/index.html?run=m03&fetch=1';
      expect(sameContent(a, 'https://g.example.com/f/index.html?run=m03&fetch=2')).toBe(true);
      expect(sameContent(a, 'https://g.example.com/f/index.html?run=m04&fetch=2')).toBe(false);
      expect(sameContent(a, 'https://h.example.com/f/index.html?run=m03')).toBe(false);
      expect(sameContent(a, 'not a url')).toBe(false);
    });
  });

  describe('full screen', () => {
    const button = (): HTMLButtonElement =>
      fixture.nativeElement.querySelector('.assurance-cmi5-launcher__expand');
    const wrapper = (): HTMLElement =>
      fixture.nativeElement.querySelector('.assurance-cmi5-launcher__wrapper');

    it('asks the browser to show the content full screen', async () => {
      fixture.detectChanges();
      const request = jest.fn().mockResolvedValue(undefined);
      Object.defineProperty(wrapper(), 'requestFullscreen', { value: request });
      Object.defineProperty(document, 'fullscreenEnabled', { value: true, configurable: true });
      expect(button().textContent?.trim()).toBe('Full screen');
      await fixture.componentInstance.toggleFullScreen();
      expect(request).toHaveBeenCalled();
    });

    it('fills the window where the browser has no full screen, and goes back on a second press or Escape', async () => {
      fixture.detectChanges();
      Object.defineProperty(document, 'fullscreenEnabled', { value: false, configurable: true });
      await fixture.componentInstance.toggleFullScreen();
      fixture.detectChanges();
      expect(wrapper().classList).toContain('assurance-cmi5-launcher__wrapper--filled');
      expect(button().textContent?.trim()).toBe('Exit full screen');
      await fixture.componentInstance.toggleFullScreen();
      fixture.detectChanges();
      expect(wrapper().classList).not.toContain('assurance-cmi5-launcher__wrapper--filled');
      await fixture.componentInstance.toggleFullScreen();
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
      fixture.detectChanges();
      expect(wrapper().classList).not.toContain('assurance-cmi5-launcher__wrapper--filled');
    });
  });
});
