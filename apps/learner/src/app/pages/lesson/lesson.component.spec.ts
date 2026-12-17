import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { CoachApi } from '@assurance/ai-tutor';
import { AuthService, TenantService } from '@assurance/auth';
import { LearningApi, type ApiCourseOutline, type ApiLesson } from '@assurance/lms-core';
import { LessonComponent } from './lesson.component';
import {
  ManagedScormPlayerComponent,
  StandardsApi,
  resetWebGraphicsCheck,
} from '@assurance/standards';
import { By } from '@angular/platform-browser';
import { HttpErrorResponse } from '@angular/common/http';
import { signal } from '@angular/core';
import { CompletionOutbox } from '../../services/completion-outbox.service';
import { SyncQueue } from '../../sync/sync-queue.service';

function lesson(over: Partial<ApiLesson> = {}): ApiLesson {
  return {
    id: 'l2',
    courseId: 'c1',
    moduleId: 'm1',
    moduleTitle: 'Secure',
    moduleLabel: 'Secure I',
    title: 'Prompt injection',
    order: 2,
    contentType: 'game',
    assetRef: '',
    externalUrl: 'https://example.com/launch',
    scormVersion: '',
    estimatedMinutes: 8,
    xpReward: 20,
    standardsManaged: false,
    transcript: '',
    frameworkTags: ['OWASP LLM01:2025'],
    keyPoints: [{ title: 'Validate input', body: 'Always.' }],
    quiz: null,
    progress: null,
    ...over,
  };
}

const summary = (id: string, title: string) => ({
  id,
  title,
  order: 1,
  contentType: 'video' as const,
  estimatedMinutes: 5,
  frameworkTags: [],
  hasQuiz: false,
  completed: false,
});

const outline = {
  id: 'c1',
  modules: [
    {
      id: 'm1',
      courseId: 'c1',
      title: 'Secure',
      label: 'Secure I',
      order: 1,
      lessons: [
        summary('l1', 'Intro'),
        summary('l2', 'Prompt injection'),
        summary('l3', 'Wrap up'),
      ],
    },
  ],
  enrollment: null,
} as unknown as ApiCourseOutline;

describe('LessonComponent', () => {
  let api: {
    lesson: jest.Mock;
    course: jest.Mock;
    complete: jest.Mock;
    enroll: jest.Mock;
    assetUrl: jest.Mock;
    game: jest.Mock;
  };
  const coach = {
    profiles: jest.fn().mockResolvedValue([]),
    courses: jest.fn().mockResolvedValue([]),
    askStream: jest.fn(),
  };
  let fixture: ComponentFixture<LessonComponent>;
  const el = (): HTMLElement => fixture.nativeElement;

  async function create(): Promise<void> {
    fixture = TestBed.createComponent(LessonComponent);
    fixture.componentRef.setInput('courseId', 'c1');
    fixture.componentRef.setInput('lessonId', 'l2');
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  }

  beforeEach(() => {
    api = {
      lesson: jest.fn(),
      course: jest.fn().mockResolvedValue(outline),
      complete: jest.fn(),
      enroll: jest.fn().mockResolvedValue({}),
      assetUrl: jest.fn(),
      game: jest.fn().mockResolvedValue({
        id: 'g1',
        title: 'Parts',
        config: {
          kind: 'sort_buckets',
          title: 'Name the parts',
          cards: [{ id: 'forks', label: 'Forks' }],
          buckets: [
            { id: 'lift', label: 'Lifts the load', correctCardIds: ['forks'] },
            { id: 'protect', label: 'Protects you', correctCardIds: [] },
          ],
        },
      }),
    };
    TestBed.configureTestingModule({
      imports: [LessonComponent],
      providers: [
        provideRouter([]),
        { provide: LearningApi, useValue: api },
        { provide: StandardsApi, useValue: { launch: jest.fn(), commit: jest.fn() } },
        { provide: AuthService, useValue: { principal: () => ({ uid: 'u1' }) } },
        { provide: TenantService, useValue: { tenantId: () => 'acme' } },
        { provide: CoachApi, useValue: coach },
        // The offline sync queue needs WebAssembly; here it declines, so an offline
        // completion lands in the outbox's own store (the same count either way).
        {
          provide: SyncQueue,
          useValue: { pending: signal([]), enqueue: jest.fn(async () => null) },
        },
      ],
    });
  });

  it('opens Otis scoped to the lesson’s module, and only loads him on first open', async () => {
    api.lesson.mockResolvedValue(lesson());
    coach.profiles.mockClear();
    coach.askStream.mockReset().mockResolvedValue({ answer: 'A', abstained: true, citations: [] });
    await create();
    const launch = el().querySelector('.ls__otis-launch') as HTMLButtonElement;
    expect(launch.textContent).toContain('Ask Otis');
    expect(el().querySelector('assurance-tutor-chat')).toBeNull();
    expect(coach.profiles).not.toHaveBeenCalled();

    launch.click();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(launch.getAttribute('aria-expanded')).toBe('true');
    const panel = el().querySelector('#ls-otis-panel') as HTMLElement;
    const input = panel.querySelector('.tutor-chat__input') as HTMLInputElement;
    input.value = 'Why?';
    input.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    (panel.querySelector('.tutor-chat__send-btn') as HTMLButtonElement).click();
    await fixture.whenStable();
    expect(coach.askStream.mock.calls[0][0]).toEqual({
      question: 'Why?',
      courseId: 'c1',
      agent: 'general',
      moduleId: lesson().moduleId,
    });
    launch.click();
    fixture.detectChanges();
    expect(panel.hidden).toBe(true);
    expect(el().querySelector('assurance-tutor-chat')).not.toBeNull(); // kept, not destroyed
  });

  it('renders label, tags, key points, open link and prev/next', async () => {
    api.lesson.mockResolvedValue(lesson());
    await create();
    const text = el().textContent ?? '';
    expect(text).toContain('SECURE I · LESSON 2 OF 3');
    expect(text).toContain('OWASP LLM01:2025');
    expect(text).toContain('About 8 min');
    expect(text).toContain('Validate input');
    expect(text).toContain('Open game content');
    expect(text).toContain('Previous: Intro');
    expect(text).toContain('Next: Wrap up');
  });

  it('plays a game lesson that points at an activity, with no manual completion', async () => {
    const gameId = '7d1b8a52-55a5-4a8e-9a37-0d7a3f9e2b11';
    api.lesson.mockResolvedValue(lesson({ assetRef: gameId, externalUrl: '' }));
    await create();
    expect(api.game).toHaveBeenCalledWith(gameId);
    expect(el().querySelector('assurance-game-lesson assurance-sort-board')).not.toBeNull();
    expect(el().textContent).not.toContain('Mark as complete');
  });

  it.each(['cmi5', 'unity'] as const)(
    'launches a %s lesson in its player and offers no manual completion',
    async (contentType) => {
      // jsdom has no WebGL. A unity lesson checks the browser can draw 3D before
      // offering "Open lesson", so give this browser a WebGL 2 context.
      resetWebGraphicsCheck();
      const getContext = jest
        .spyOn(HTMLCanvasElement.prototype, 'getContext')
        .mockReturnValue({ getExtension: () => null } as never);
      api.lesson.mockResolvedValue(lesson({ contentType }));
      await create();
      expect(el().querySelector('assurance-managed-cmi5-player')).not.toBeNull();
      expect(el().textContent).toContain('Open lesson');
      expect(el().textContent).not.toContain('Mark as complete');
      getContext.mockRestore();
    },
  );

  it('tells the learner a floor check is signed off by their supervisor, with no button', async () => {
    api.lesson.mockResolvedValue(lesson({ contentType: 'signoff', externalUrl: '' }));
    await create();
    expect(el().textContent).toContain('Ask your supervisor for your floor check');
    expect(el().textContent).toContain('Validate input');
    expect(el().textContent).not.toContain('Mark as complete');
  });

  it('offers to ask a qualified person about the lesson', async () => {
    api.lesson.mockResolvedValue(lesson({ contentType: 'video' }));
    await create();
    const link = el().querySelector('.ls__ask a') as HTMLAnchorElement;
    expect(link.textContent).toContain('Ask a qualified person');
    expect(link.getAttribute('href')).toContain('/support/new?subject=Question%20about');
    expect(link.getAttribute('href')).toContain('category=lesson');
  });

  it('shows who signed off a finished floor check', async () => {
    api.lesson.mockResolvedValue(
      lesson({
        contentType: 'signoff',
        externalUrl: '',
        progress: {
          completedAt: '2026-12-16T15:00:00Z',
          score: null,
          runtime: { signoff: { at: '2026-12-16T15:00:00Z', byName: 'Tom Trainer', note: 'Nice' } },
        },
      }),
    );
    await create();
    expect(el().textContent).toContain('by Tom Trainer');
    expect(el().textContent).toContain('Nice');
    expect(el().textContent).not.toContain('Ask your supervisor');
  });

  it('plays an uploaded video from a signed URL', async () => {
    const id = '0b6f2c1e-3d4a-4f5b-8c9d-1e2f3a4b5c6d';
    api.lesson.mockResolvedValue(
      lesson({ contentType: 'video', externalUrl: '', assetRef: `asset:${id}` }),
    );
    api.assetUrl.mockResolvedValue({ url: 'https://files.example/v.mp4?sig=1', expiresIn: 900 });
    await create();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(api.assetUrl).toHaveBeenCalledWith(id);
    expect(el().querySelector('video')?.getAttribute('src')).toBe(
      'https://files.example/v.mp4?sig=1',
    );
  });

  it('marks a quiz-less lesson complete via the API and shows progress', async () => {
    api.lesson.mockResolvedValue(lesson());
    api.complete.mockResolvedValue({ progressPct: 66, completed: false, firstCompletion: true });
    await create();
    const btn = Array.from(el().querySelectorAll('button')).find((b) =>
      b.textContent?.includes('Mark as complete'),
    ) as HTMLButtonElement;
    btn.click();
    await new Promise((r) => setTimeout(r)); // the outbox adds an async hop
    fixture.detectChanges();
    expect(api.complete).toHaveBeenCalledWith('l2');
    expect(el().textContent).toContain('Course progress: 66%');
  });

  it('saves the completion on the device when the API is unreachable', async () => {
    api.lesson.mockResolvedValue(lesson());
    api.complete.mockImplementation(async () => {
      throw new HttpErrorResponse({ status: 0 });
    });
    await create();
    const btn = Array.from(el().querySelectorAll('button')).find((b) =>
      b.textContent?.includes('Mark as complete'),
    ) as HTMLButtonElement;
    btn.click();
    await new Promise((r) => setTimeout(r)); // the outbox adds an async hop
    fixture.detectChanges();
    expect(el().textContent).toContain('Saved on this device');
    expect(el().textContent).not.toContain('Mark as complete');
    expect(el().querySelector('.ls__error')).toBeNull();
    expect(TestBed.inject(CompletionOutbox).pendingCount()).toBe(1);
  });

  it('still shows an error when the server refuses the completion', async () => {
    api.lesson.mockResolvedValue(lesson());
    api.complete.mockImplementation(async () => {
      throw new HttpErrorResponse({ status: 409, error: { detail: 'Finish the quiz.' } });
    });
    await create();
    const btn = Array.from(el().querySelectorAll('button')).find((b) =>
      b.textContent?.includes('Mark as complete'),
    ) as HTMLButtonElement;
    btn.click();
    await new Promise((r) => setTimeout(r)); // the outbox adds an async hop
    fixture.detectChanges();
    expect(el().querySelector('.ls__error')?.textContent).toContain('Finish the quiz.');
    expect(TestBed.inject(CompletionOutbox).pendingCount()).toBe(0);
  });

  it('hides Mark as complete when the lesson has a quiz', async () => {
    api.lesson.mockResolvedValue(
      lesson({
        quiz: {
          id: 'q',
          title: 'Check',
          mode: 'check',
          passThreshold: 70,
          maxAttempts: null,
          questions: [],
          answered: {},
        },
      }),
    );
    await create();
    expect(el().textContent).not.toContain('Mark as complete');
    expect(el().querySelector('assurance-knowledge-check')).not.toBeNull();
  });

  it('uses the managed player and does not allow manual completion of a package', async () => {
    api.lesson.mockResolvedValue(lesson({ contentType: 'scorm', standardsManaged: true }));
    await create();
    expect(el().querySelector('assurance-managed-scorm-player')).not.toBeNull();
    expect(el().textContent).not.toContain('Mark as complete');
    expect(api.complete).not.toHaveBeenCalled();
    const player: ManagedScormPlayerComponent = fixture.debugElement.query(
      By.directive(ManagedScormPlayerComponent),
    ).componentInstance;
    jest.spyOn(player, 'hasUnsavedChanges').mockReturnValue(true);
    const confirm = jest.spyOn(window, 'confirm').mockReturnValue(false);
    expect(fixture.componentInstance.canLeave()).toBe(false);
    expect(confirm).toHaveBeenCalled();
    confirm.mockRestore();
  });

  it('shows an error state with retry when loading fails', async () => {
    api.lesson.mockRejectedValue(new Error('down'));
    await create();
    expect(el().querySelector('[role="alert"]')?.textContent).toContain(
      'Could not load this lesson',
    );
    api.lesson.mockResolvedValue(lesson());
    (el().querySelector('[role="alert"] button') as HTMLButtonElement).click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(el().textContent).toContain('Prompt injection');
  });

  it('renders a native video element for a video file', async () => {
    api.lesson.mockResolvedValue(
      lesson({ contentType: 'video', externalUrl: 'https://cdn.example.com/a.mp4' }),
    );
    await create();
    expect(el().querySelector('video')?.getAttribute('src')).toBe('https://cdn.example.com/a.mp4');
  });

  it('enrolls the learner on a deep link to a published, un-enrolled course', async () => {
    const published = { ...outline, status: 'published' } as unknown as ApiCourseOutline;
    const enrolled = { ...published, enrollment: { id: 'e1' } } as unknown as ApiCourseOutline;
    api.course.mockResolvedValueOnce(published).mockResolvedValueOnce(enrolled);
    api.lesson.mockResolvedValue(lesson());
    await create();
    await new Promise((r) => setTimeout(r));
    fixture.detectChanges();
    expect(api.enroll).toHaveBeenCalledWith('c1');
    expect(api.course).toHaveBeenCalledTimes(2);
    expect(el().textContent).toContain('Prompt injection');
  });

  it('does not enroll when already enrolled or the course is not published', async () => {
    api.lesson.mockResolvedValue(lesson());
    await create(); // outline: enrollment null but status undefined
    expect(api.enroll).not.toHaveBeenCalled();
  });
});
