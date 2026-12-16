import { TestBed } from '@angular/core/testing';
import { Component, signal } from '@angular/core';
import { Router, provideRouter } from '@angular/router';
import { TranslocoTestingModule } from '@jsverse/transloco';
import { ASSURANCE_ENV, type AssuranceEnvironment, AuthService } from '@assurance/auth';
import { ConnectivityService } from '@assurance/ui';
import { AppComponent } from './app.component';
import { CompletionOutbox } from './services/completion-outbox.service';

const transloco = () =>
  TranslocoTestingModule.forRoot({
    langs: { en: {} },
    translocoConfig: { availableLangs: ['en'], defaultLang: 'en' },
    preloadLangs: true,
  });
const authStub = { principal: signal(null), me: signal(null), signOutUser: jest.fn() };

const testEnv: AssuranceEnvironment = {
  production: false,
  rootDomain: 'localhost',
  apiBaseUrl: '',
};

describe('Learner AppComponent', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AppComponent, transloco()],
      providers: [
        provideRouter([]),
        { provide: ASSURANCE_ENV, useValue: testEnv },
        { provide: AuthService, useValue: authStub },
      ],
    }).compileComponents();
  });

  it('creates and renders the brand', () => {
    const fixture = TestBed.createComponent(AppComponent);
    fixture.detectChanges();
    expect(fixture.componentInstance).toBeTruthy();
    expect(fixture.nativeElement.textContent).toContain('Soteria Forge');
  });
});

// ---------------------------------------------------------------------------
// Offline banner counts the completion outbox
// ---------------------------------------------------------------------------
describe('Learner AppComponent — offline banner', () => {
  const online = signal(true);
  const queued = signal(0);

  beforeEach(async () => {
    online.set(true);
    queued.set(0);
    await TestBed.configureTestingModule({
      imports: [AppComponent, transloco()],
      providers: [
        provideRouter([]),
        { provide: ASSURANCE_ENV, useValue: testEnv },
        { provide: AuthService, useValue: authStub },
        { provide: ConnectivityService, useValue: { online } },
        { provide: CompletionOutbox, useValue: { pendingCount: queued.asReadonly() } },
      ],
    }).compileComponents();
  });

  it('shows the banner offline without promising a sync when nothing is queued', () => {
    const fixture = TestBed.createComponent(AppComponent);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.assurance-offline-banner')).toBeNull();

    online.set(false);
    fixture.detectChanges();
    const banner: HTMLElement = fixture.nativeElement.querySelector('.assurance-offline-banner');
    expect(banner).not.toBeNull();
    expect(banner.textContent).toContain('Reconnect to save');
    expect(banner.textContent).not.toContain('pending');
    expect(banner.textContent).not.toContain('will sync');
  });

  it('shows how many completions are waiting to be sent', () => {
    const fixture = TestBed.createComponent(AppComponent);
    online.set(false);
    queued.set(2);
    fixture.detectChanges();
    const banner: HTMLElement = fixture.nativeElement.querySelector('.assurance-offline-banner');
    expect(banner.textContent).toContain('2 updates will sync when you');
  });
});

// ---------------------------------------------------------------------------
// Soteria Forge shell — route data drives crumbs, bare (auth) and dark (Engage)
// ---------------------------------------------------------------------------
describe('Learner AppComponent — Forge shell route hooks', () => {
  @Component({ standalone: true, template: '<h1>Page</h1>' })
  class StubPage {}

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AppComponent, transloco()],
      providers: [
        provideRouter([
          { path: '', component: StubPage, data: { crumbs: [{ label: 'Home' }] } },
          { path: 'login', component: StubPage, data: { sfShell: 'none' } },
          {
            path: 'engage',
            component: StubPage,
            data: { sfShell: 'dark', crumbs: [{ label: 'Engage' }] },
          },
        ]),
        { provide: ASSURANCE_ENV, useValue: testEnv },
        { provide: AuthService, useValue: authStub },
      ],
    }).compileComponents();
  });

  async function go(url: string) {
    const fixture = TestBed.createComponent(AppComponent);
    fixture.detectChanges();
    await TestBed.inject(Router).navigateByUrl(url);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  it('renders the rail + breadcrumb from route data', async () => {
    const el = await go('/');
    expect(el.querySelectorAll('nav.sf-rail .sf-rail__item').length).toBe(9); // + Arcade, Ideas, Support
    expect(
      el.querySelector('nav[aria-label="Breadcrumb"] [aria-current="page"]')?.textContent,
    ).toBe('Home');
  });

  it('drops the chrome on auth pages (sfShell: none)', async () => {
    const el = await go('/login');
    expect(el.querySelector('nav.sf-rail')).toBeNull();
    expect(el.querySelector('main#main-content h1')).not.toBeNull();
  });

  it('switches to the dark Engage variant (sfShell: dark)', async () => {
    const el = await go('/engage');
    expect(el.querySelector('sf-app-shell')?.classList).toContain('sf-shell--dark');
  });
});
