import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import type { ApiAward } from '@assurance/lms-core';
import { SfAvatarFx } from '@assurance/ui';
import { LearnerProfileStore } from '../../services/learner-profile.store';
import { AwardOverlayComponent } from './award-overlay.component';

const award: ApiAward = {
  awarded: 30,
  totalXp: 130,
  level: 2,
  leveledUp: false,
  streakDays: 4,
  streakExtended: true,
  badges: [],
};

describe('AwardOverlayComponent', () => {
  let fixture: ComponentFixture<AwardOverlayComponent>;
  const el = () => fixture.nativeElement as HTMLElement;

  const picture = signal<string | null>(null);
  const avatar = signal('');
  const celebrate = jest.fn();

  async function create(value: ApiAward, courseCompleted = false): Promise<void> {
    fixture = TestBed.createComponent(AwardOverlayComponent);
    fixture.componentRef.setInput('award', value);
    fixture.componentRef.setInput('courseCompleted', courseCompleted);
    fixture.detectChanges();
    await fixture.whenStable();
  }

  beforeEach(() => {
    picture.set(null);
    avatar.set('');
    celebrate.mockReset();
    TestBed.configureTestingModule({
      imports: [AwardOverlayComponent],
      providers: [
        { provide: LearnerProfileStore, useValue: { liveAvatarSrc: picture, avatar } },
        { provide: SfAvatarFx, useValue: { celebrate } },
      ],
    });
  });

  it('shows the medal alone when the learner has no picture', async () => {
    await create(award);
    expect(el().querySelector('.ao__medal')).not.toBeNull();
    expect(el().querySelector('.ao__avatar')).toBeNull();
  });

  it('puts the learner avatar in the middle, cheering for what they earned', async () => {
    picture.set('assets/avatars/live/welder.svg');
    avatar.set('preset:welder');
    await create({ ...award, leveledUp: true });
    const face = el().querySelector('.ao__avatar');
    expect(face?.getAttribute('data-avfx')).toBe('level');
    expect(face?.classList).not.toContain('sf-avfx--photo');
    expect(face?.querySelector('img')?.getAttribute('src')).toBe('assets/avatars/live/welder.svg');
    expect(el().querySelector('.ao__pin')).not.toBeNull();
  });

  it('frames an uploaded photo', async () => {
    picture.set('https://x/p.jpg');
    avatar.set('photo');
    await create(award);
    expect(el().querySelector('.ao__avatar')?.classList).toContain('sf-avfx--photo');
  });

  it('calls out a finished course', async () => {
    picture.set('assets/avatars/live/welder.svg');
    await create(award, true);
    expect(el().textContent).toContain('Course complete');
    expect(el().querySelector('.ao__avatar')?.getAttribute('data-avfx')).toBe('course');
  });

  it('hands the reaction to the top-bar avatar on close', async () => {
    await create({
      ...award,
      badges: [
        { id: 'b1', key: 'recruit', name: 'Recruit', icon: 'badge-recruit', kind: 'mission' },
      ],
    });
    fixture.destroy();
    expect(celebrate).toHaveBeenCalledWith('badge');
  });

  it('is a labelled modal dialog that focuses Continue', async () => {
    await create(award);
    const dialog = el().querySelector('[role="dialog"]');
    expect(dialog?.getAttribute('aria-modal')).toBe('true');
    expect(el().querySelector('#ao-title')?.textContent).toContain('+30 XP');
    expect(document.activeElement).toBe(el().querySelector('button'));
  });

  it('reports the streak in words and the level without celebrating a level-up', async () => {
    await create(award);
    expect(el().textContent).toContain('Streak: 4 days');
    expect(el().textContent).toContain('Lesson complete');
    expect(el().textContent).toContain('Level 2 · 130 XP in total');
  });

  it('announces a level-up', async () => {
    await create({ ...award, leveledUp: true, level: 3 });
    expect(el().textContent).toContain('Level up');
    expect(el().textContent).toContain('You reached level 3');
  });

  it('names the badges and credentials the completion earned', async () => {
    await create({
      ...award,
      badges: [
        { id: 'b1', key: 'recruit', name: 'Recruit', icon: 'badge-recruit', kind: 'mission' },
        { id: 'b2', key: 'ai', name: 'AI-Ready', icon: 'badge-shield-check', kind: 'credential' },
      ],
    });
    expect(el().textContent).toContain('Badge: Recruit');
    expect(el().textContent).toContain('Credential: AI-Ready');
  });

  it('shows "Nice work" when only the streak moved', async () => {
    await create({ ...award, awarded: 0 });
    expect(el().querySelector('#ao-title')?.textContent).toContain('Nice work');
  });

  it('closes from Continue, the scrim and Escape, but not from inside the panel', async () => {
    await create(award);
    let closed = 0;
    fixture.componentInstance.closed.subscribe(() => closed++);
    el().querySelector<HTMLElement>('[role="dialog"]')?.click();
    expect(closed).toBe(0);
    el().querySelector('button')?.click();
    el().querySelector<HTMLElement>('.ao')?.click();
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    expect(closed).toBe(3);
  });
});
