import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { AnnouncementsApi, type ApiSentAnnouncement } from './announcements-api';
import { AnnouncementsComponent } from './announcements.component';

const sent: ApiSentAnnouncement = {
  id: 'a1',
  title: 'Stand-down',
  body: 'Friday 7am',
  url: '',
  createdAt: '2026-12-15T12:00:00Z',
  source: 'organization',
  sourceName: 'Lakewood',
  audience: 12,
  pushed: 5,
  sentBy: 'Pat Admin',
};

describe('AnnouncementsComponent', () => {
  let fixture: ComponentFixture<AnnouncementsComponent>;
  const api = { list: jest.fn(), send: jest.fn() };
  const el = () => fixture.nativeElement as HTMLElement;

  async function settle(): Promise<void> {
    await new Promise((resolve) => setTimeout(resolve));
    await fixture.whenStable();
    fixture.detectChanges();
  }

  async function setup(platform = false): Promise<void> {
    await TestBed.configureTestingModule({
      imports: [AnnouncementsComponent],
      providers: [{ provide: AnnouncementsApi, useValue: api }],
    }).compileComponents();
    fixture = TestBed.createComponent(AnnouncementsComponent);
    fixture.componentRef.setInput('platform', platform);
    fixture.detectChanges();
    await settle();
  }

  function type(selector: string, value: string): void {
    const input = el().querySelector<HTMLInputElement | HTMLTextAreaElement>(selector)!;
    input.value = value;
    input.dispatchEvent(new Event('input'));
  }

  function submit(): void {
    el().querySelector('form')!.dispatchEvent(new Event('submit'));
  }

  beforeEach(() => {
    jest.resetAllMocks();
    api.list.mockResolvedValue([]);
  });

  it('asks before sending, then sends and lists it', async () => {
    await setup();
    expect(api.list).toHaveBeenCalledWith(false);
    type('input[name="title"]', ' Stand-down ');
    type('textarea[name="body"]', 'Friday 7am');
    await settle();
    submit();
    await settle();
    expect(api.send).not.toHaveBeenCalled();
    expect(el().textContent).toContain('everyone in your organization');
    api.send.mockResolvedValue(sent);
    api.list.mockResolvedValue([sent]);
    submit();
    await settle();
    expect(api.send).toHaveBeenCalledWith(
      { title: 'Stand-down', body: 'Friday 7am', url: '' },
      false,
    );
    expect(el().textContent).toContain('5 of 12 people have the app');
    expect(el().textContent).toContain('Pat Admin');
  });

  it('on the superadmin console it goes to everyone', async () => {
    await setup(true);
    expect(api.list).toHaveBeenCalledWith(true);
    expect(el().textContent).toContain('every member of every organization');
  });

  it('says when the daily limit is reached', async () => {
    await setup();
    type('input[name="title"]', 'T');
    type('textarea[name="body"]', 'B');
    await settle();
    submit();
    await settle();
    api.send.mockImplementation(async () => {
      throw new HttpErrorResponse({ status: 429 });
    });
    submit();
    await settle();
    expect(el().textContent).toContain('limit for today');
  });
});
