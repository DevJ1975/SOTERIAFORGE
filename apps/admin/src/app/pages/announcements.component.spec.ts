import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { provideRouter } from '@angular/router';
import { AnnouncementsApi, type Announcement } from '@assurance/lms-core';
import { AnnouncementsComponent } from './announcements.component';

function row(overrides: Partial<Announcement> = {}): Announcement {
  return {
    id: 'a1',
    title: 'Shutdown Friday',
    body: 'Plant closed.',
    link: '',
    fromForge: false,
    audience: 'everyone',
    createdAt: '2026-12-16T12:00:00Z',
    sentPush: true,
    pushedTo: 12,
    removed: false,
    ...overrides,
  };
}

describe('AnnouncementsComponent', () => {
  let fixture: ComponentFixture<AnnouncementsComponent>;
  const api = { manage: jest.fn(), send: jest.fn(), remove: jest.fn() };
  const el = () => fixture.nativeElement as HTMLElement;

  async function settle(): Promise<void> {
    await new Promise((resolve) => setTimeout(resolve));
    await fixture.whenStable();
    fixture.detectChanges();
  }

  async function type(selector: string, value: string): Promise<void> {
    const input = el().querySelector<HTMLInputElement | HTMLTextAreaElement>(selector)!;
    input.value = value;
    input.dispatchEvent(new Event('input'));
    await settle();
  }

  async function create(rows: Announcement[]): Promise<void> {
    api.manage.mockResolvedValue(rows);
    await TestBed.configureTestingModule({
      imports: [AnnouncementsComponent],
      providers: [provideRouter([]), { provide: AnnouncementsApi, useValue: api }],
    }).compileComponents();
    fixture = TestBed.createComponent(AnnouncementsComponent);
    fixture.detectChanges();
    await settle();
  }

  beforeEach(() => {
    jest.resetAllMocks();
    jest.spyOn(window, 'confirm').mockReturnValue(true);
  });

  it('sends one and says how many people were notified', async () => {
    await create([]);
    expect(el().textContent).toContain('Nothing sent yet.');
    await type('input[name="title"]', ' Shutdown Friday ');
    await type('textarea[name="body"]', 'Plant closed.');
    api.send.mockResolvedValue(row());
    api.manage.mockResolvedValue([row()]);
    el().querySelector('form')!.dispatchEvent(new Event('submit'));
    await settle();
    expect(api.send).toHaveBeenCalledWith({
      title: 'Shutdown Friday',
      body: 'Plant closed.',
      link: '',
      audience: 'everyone',
      push: true,
    });
    expect(el().textContent).toContain('12 people were notified');
    expect(el().textContent).toContain('notified 12 people');
  });

  it('shows the daily-limit refusal', async () => {
    await create([]);
    await type('input[name="title"]', 'x');
    await type('textarea[name="body"]', 'y');
    api.send.mockImplementation(async () => {
      throw new HttpErrorResponse({ status: 400, error: { detail: 'Try again tomorrow.' } });
    });
    el().querySelector('form')!.dispatchEvent(new Event('submit'));
    await settle();
    expect(el().querySelector('[role="alert"]')?.textContent).toContain('Try again tomorrow.');
  });

  it("removes one but never Forge's own", async () => {
    await create([row(), row({ id: 'f1', title: 'From Forge', fromForge: true })]);
    const removes = Array.from(el().querySelectorAll('button')).filter((b) =>
      b.textContent?.includes('Remove'),
    );
    expect(removes).toHaveLength(1);
    api.remove.mockResolvedValue(undefined);
    api.manage.mockResolvedValue([row({ removed: true })]);
    removes[0].click();
    await settle();
    expect(api.remove).toHaveBeenCalledWith('a1');
    expect(el().textContent).toContain('Notifications already delivered stay on phones.');
  });

  it('sends nothing when the admin cancels', async () => {
    await create([]);
    await type('input[name="title"]', 'x');
    await type('textarea[name="body"]', 'y');
    jest.spyOn(window, 'confirm').mockReturnValue(false);
    el().querySelector('form')!.dispatchEvent(new Event('submit'));
    await settle();
    expect(api.send).not.toHaveBeenCalled();
  });
});
