import { TestBed } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { provideRouter } from '@angular/router';
import { AuthoringApi, BuilderApi, type Deck, type DeckDraft } from '@assurance/lms-core';
import { SlideBuilderComponent } from './slide-builder.component';

const stats = {
  slides: 0,
  visibleSlides: 0,
  words: 0,
  narrationChars: 0,
  narratedSlides: 0,
  questions: 0,
  videos: 0,
  pictures: 0,
  estimatedMinutes: 0,
};

function draft(deck: Deck, revision = 0, extra: Partial<DeckDraft> = {}): DeckDraft {
  return { lessonId: 'l1', deck, revision, publishedVersion: null, issues: [], stats, ...extra };
}

const oneSlide: Deck = {
  format: 1,
  slides: [{ id: 's-1', title: 'Lock it out', blocks: [] }],
};

describe('SlideBuilderComponent', () => {
  const builder = {
    draft: jest.fn(),
    saveDraft: jest.fn(),
    publish: jest.fn(),
    voices: jest.fn(),
    clips: jest.fn(),
    setClip: jest.fn(),
    removeClip: jest.fn(),
  };
  const authoring = {
    lesson: jest.fn(),
    games: jest.fn(),
    uploadAsset: jest.fn(),
    assetUrl: jest.fn(),
  };

  beforeEach(() => {
    Object.values(builder).forEach((f) => f.mockReset());
    Object.values(authoring).forEach((f) => f.mockReset());
    authoring.lesson.mockResolvedValue({ id: 'l1', title: 'Lockout basics', quiz: null });
    authoring.games.mockResolvedValue([]);
    builder.clips.mockResolvedValue({ clips: {} });
    builder.voices.mockResolvedValue([
      {
        id: 'af_heart',
        name: 'Heart',
        gender: 'female',
        language: 'American English',
        lang: 'en-US',
        style: 'Warm',
      },
      {
        id: 'bm_george',
        name: 'George',
        gender: 'male',
        language: 'British English',
        lang: 'en-GB',
        style: 'Calm',
      },
    ]);
    TestBed.configureTestingModule({
      imports: [SlideBuilderComponent],
      providers: [
        provideRouter([]),
        { provide: BuilderApi, useValue: builder },
        { provide: AuthoringApi, useValue: authoring },
      ],
    });
  });

  afterEach(() => jest.useRealTimers());

  async function open(deck: Deck = oneSlide, revision = 1) {
    builder.draft.mockResolvedValue(draft(deck, revision));
    const fixture = TestBed.createComponent(SlideBuilderComponent);
    fixture.componentRef.setInput('id', 'c1');
    fixture.componentRef.setInput('lessonId', 'l1');
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    // Timers are faked only once the page is open: whenStable waits on real ones.
    jest.useFakeTimers();
    return fixture;
  }

  function click(el: HTMLElement, selector: string) {
    (el.querySelector(selector) as HTMLElement).click();
  }

  it('starts an empty lesson with one big Add button', async () => {
    const fixture = await open({ format: 1, slides: [] }, 0);
    expect(fixture.nativeElement.textContent).toContain("Let's build your first slide.");
  });

  it('adds a slide and a text block, then saves on its own with the revision', async () => {
    const fixture = await open();
    const el: HTMLElement = fixture.nativeElement;
    click(el, '[data-testid="tile-text"]');
    fixture.detectChanges();
    expect(el.querySelector('textarea[aria-label="Text"]')).not.toBeNull();
    expect(el.querySelector('textarea[aria-label="Text"]')?.getAttribute('spellcheck')).toBe(
      'true',
    );

    builder.saveDraft.mockResolvedValue(draft(oneSlide, 2));
    jest.advanceTimersByTime(1300);
    await Promise.resolve();
    expect(builder.saveDraft).toHaveBeenCalledTimes(1);
    const [lessonId, deck, revision] = builder.saveDraft.mock.calls[0];
    expect(lessonId).toBe('l1');
    expect(revision).toBe(1);
    expect(deck.slides[0].blocks[0].type).toBe('text');
  });

  it('writes a question on the slide: answers, the right one and its XP', async () => {
    const fixture = await open();
    const el: HTMLElement = fixture.nativeElement;
    click(el, '[data-testid="tile-question"]');
    fixture.detectChanges();
    const type = (selector: string, value: string) => {
      const input = el.querySelector(selector) as HTMLInputElement | HTMLTextAreaElement;
      input.value = value;
      input.dispatchEvent(new Event('input'));
      fixture.detectChanges();
    };
    type('#sb-qp', 'What do you do first?');
    type('[data-testid="answer-0"]', 'Lock it out');
    type('[data-testid="answer-1"]', 'Open the panel');
    click(el, '[data-testid="add-answer"]');
    fixture.detectChanges();
    click(el, '[data-testid="right-0"]');
    fixture.detectChanges();
    (
      Array.from(el.querySelectorAll('[role="radio"]')).find(
        (b) => b.textContent?.trim() === '20 XP',
      ) as HTMLElement
    ).click();
    fixture.detectChanges();
    // The slide on the canvas shows it, with the right answer ticked.
    expect(
      el.querySelector('.sb__canvas, .sb__stage, assurance-slide-view')?.textContent,
    ).toContain('What do you do first?');

    builder.saveDraft.mockResolvedValue(draft(oneSlide, 2));
    jest.advanceTimersByTime(1300);
    await Promise.resolve();
    const [, deck] = builder.saveDraft.mock.calls.at(-1);
    const q = deck.slides[0].blocks[0];
    expect(q.type).toBe('question');
    expect(q.prompt).toBe('What do you do first?');
    expect(q.choices.map((c: { text: string }) => c.text)).toEqual([
      'Lock it out',
      'Open the panel',
      '',
    ]);
    expect(q.correct).toEqual([q.choices[0].id]);
    expect(q.xp).toBe(20);
  });

  it('undo takes the last change back', async () => {
    const fixture = await open();
    const el: HTMLElement = fixture.nativeElement;
    click(el, '[data-testid="add-slide"]');
    fixture.detectChanges();
    expect(el.querySelectorAll('.sb__thumb')).toHaveLength(2);
    click(el, '.sb__top .sb__tool');
    fixture.detectChanges();
    expect(el.querySelectorAll('.sb__thumb')).toHaveLength(1);
  });

  it('sets a transition on every slide and a background colour', async () => {
    const two: Deck = {
      format: 1,
      slides: [
        { id: 's-1', title: 'One', blocks: [] },
        { id: 's-2', title: 'Two', blocks: [] },
      ],
    };
    const fixture = await open(two);
    const el: HTMLElement = fixture.nativeElement;
    click(el, '.sb__tabs button:nth-child(2)');
    fixture.detectChanges();
    const fade = Array.from(el.querySelectorAll('[data-testid="transitions"] button')).find(
      (b) => b.textContent?.trim() === 'Fade',
    ) as HTMLElement;
    fade.click();
    fixture.detectChanges();
    click(el, '.sb__link');
    click(el, '[aria-label="Colour #0B3D5C"]');
    fixture.detectChanges();

    builder.saveDraft.mockResolvedValue(draft(two, 2));
    jest.advanceTimersByTime(1300);
    await Promise.resolve();
    const deck: Deck = builder.saveDraft.mock.calls[0][1];
    expect(deck.slides.map((s) => s.transition)).toEqual(['fade', 'fade']);
    expect(deck.slides[0].background).toEqual({ kind: 'color', color: '#0B3D5C' });
  });

  it('offers the voices grouped by language', async () => {
    const fixture = await open();
    const el: HTMLElement = fixture.nativeElement;
    click(el, '.sb__tabs button:nth-child(3)');
    fixture.detectChanges();
    const groups = Array.from(el.querySelectorAll('[data-testid="voice"] optgroup')).map((g) =>
      g.getAttribute('label'),
    );
    expect(groups).toEqual(['American English', 'British English']);
    expect(el.querySelector('[data-testid="voice"]')?.textContent).toContain('George, man');
  });

  it('lists blockers and spelling, and only publishes once they are fixed', async () => {
    builder.draft.mockResolvedValue(
      draft(oneSlide, 1, {
        issues: [
          {
            severity: 'blocker',
            code: 'missing_alt',
            message: 'Slide 1: describe the picture.',
            slideId: 's-1',
            blockId: null,
          },
          {
            severity: 'warning',
            code: 'spelling',
            message: 'Slide 1: check the spelling of “safty” (safety?).',
            slideId: 's-1',
            blockId: null,
            words: ['safty'],
          },
        ],
      }),
    );
    const fixture = TestBed.createComponent(SlideBuilderComponent);
    fixture.componentRef.setInput('id', 'c1');
    fixture.componentRef.setInput('lessonId', 'l1');
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const el: HTMLElement = fixture.nativeElement;
    click(el, '[data-testid="open-publish"]');
    fixture.detectChanges();
    expect(el.querySelector('[data-testid="issues"]')?.textContent).toContain('safty');
    expect((el.querySelector('[data-testid="publish"]') as HTMLButtonElement).disabled).toBe(true);
  });

  it('shows a reload banner when someone else saved first', async () => {
    const fixture = await open();
    builder.saveDraft.mockRejectedValue(new HttpErrorResponse({ status: 409 }));
    click(fixture.nativeElement, '[data-testid="add-slide"]');
    jest.advanceTimersByTime(1300);
    await Promise.resolve();
    await Promise.resolve();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Someone else saved this lesson');
  });

  describe('video from your computer', () => {
    const createObjectURL = jest.fn(() => 'blob:clip');
    const original = URL.createObjectURL;

    beforeEach(() => {
      URL.createObjectURL = createObjectURL;
    });
    afterEach(() => {
      URL.createObjectURL = original;
    });

    function choose(el: HTMLElement, file: File) {
      const input = el.querySelector('[data-testid="clip-file"]') as HTMLInputElement;
      Object.defineProperty(input, 'files', { value: [file], configurable: true });
      input.dispatchEvent(new Event('change'));
    }

    async function settle(fixture: { detectChanges(): void }) {
      await jest.advanceTimersByTimeAsync(0);
      fixture.detectChanges();
    }

    it('uploads the video, puts it on the open slide and shows it', async () => {
      const fixture = await open();
      const el: HTMLElement = fixture.nativeElement;
      authoring.uploadAsset.mockResolvedValue({ id: 'a1', assetRef: 'asset:a1' });
      builder.setClip.mockResolvedValue({ clips: { 's-1': 'asset:a1' } });
      const file = new File(['x'], 'tail-swing.mp4', { type: 'video/mp4' });
      choose(el, file);
      await settle(fixture);
      expect(authoring.uploadAsset).toHaveBeenCalledWith(file, 'tail-swing.mp4');
      expect(builder.setClip).toHaveBeenCalledWith('l1', 's-1', 'asset:a1');
      expect(el.querySelector('video')?.getAttribute('src')).toBe('blob:clip');

      builder.removeClip.mockResolvedValue({ clips: {} });
      click(el, '[data-testid="clip-remove"]');
      await settle(fixture);
      expect(builder.removeClip).toHaveBeenCalledWith('l1', 's-1');
      expect(el.querySelector('video')).toBeNull();
    });

    it('shows videos already on the lesson and refuses a file that is not a video', async () => {
      builder.clips.mockResolvedValue({ clips: { 's-1': 'asset:a9' } });
      authoring.assetUrl.mockResolvedValue({ url: '/signed/a9.mp4', expiresIn: 300 });
      const fixture = await open();
      await settle(fixture);
      const el: HTMLElement = fixture.nativeElement;
      expect(authoring.assetUrl).toHaveBeenCalledWith('a9');
      expect(el.querySelector('video')?.getAttribute('src')).toBe('/signed/a9.mp4');

      choose(el, new File(['x'], 'notes.pdf', { type: 'application/pdf' }));
      await settle(fixture);
      expect(authoring.uploadAsset).not.toHaveBeenCalled();
      expect(el.textContent).toContain("isn't a video");
    });
  });
});
