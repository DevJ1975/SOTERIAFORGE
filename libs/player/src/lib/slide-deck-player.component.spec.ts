import { TestBed } from '@angular/core/testing';
import type { Deck } from '@assurance/lms-core';
import { SlideDeckPlayerComponent, transitionClass } from './slide-deck-player.component';

const deck: Deck = {
  format: 1,
  slides: [
    { id: 's1', title: 'Lock it out', blocks: [{ type: 'text', id: 't1', text: 'Step one' }] },
    { id: 's2', title: 'Hidden', blocks: [], hidden: true },
    {
      id: 's3',
      title: 'Tag it out',
      blocks: [{ type: 'callout', id: 'c1', tone: 'hazard', text: 'Stored energy' }],
      transition: 'fade',
      background: { kind: 'color', color: '#0B3D5C' },
    },
  ],
};

describe('SlideDeckPlayerComponent', () => {
  function render() {
    const fixture = TestBed.createComponent(SlideDeckPlayerComponent);
    fixture.componentRef.setInput('deck', deck);
    fixture.detectChanges();
    return fixture;
  }

  it('skips hidden slides and moves with Next and Back', () => {
    const fixture = render();
    const el: HTMLElement = fixture.nativeElement;
    expect(el.textContent).toContain('Slide 1 of 2');
    expect(el.textContent).toContain('Lock it out');
    fixture.componentInstance.go(1);
    fixture.detectChanges();
    expect(el.textContent).toContain('Slide 2 of 2');
    expect(el.textContent).toContain('Stored energy');
    expect(el.textContent).toContain('Finish');
    expect(el.querySelector('assurance-slide-view')?.className).toContain('deck__in--fade');
  });

  it('puts light text on a dark background colour', () => {
    const fixture = render();
    fixture.componentInstance.go(1);
    fixture.detectChanges();
    const slide = fixture.nativeElement.querySelector('.slide') as HTMLElement;
    expect(slide.style.color).toBe('rgb(255, 255, 255)');
  });

  it('names a transition class per direction', () => {
    expect(transitionClass('slide', false)).toBe('deck__in--slide-back');
    expect(transitionClass(undefined, true)).toBe('');
  });

  describe('narration', () => {
    const narrated: Deck = {
      format: 1,
      slides: [
        {
          id: 's1',
          title: 'One',
          blocks: [],
          narration: { script: 'Belt on, every time.', voice: '' },
        },
        {
          id: 's2',
          title: 'Two',
          blocks: [],
          narration: { script: 'Give the tail room.', voice: '' },
        },
        { id: 's3', title: 'Three', blocks: [] },
      ],
    };
    let play: jest.SpyInstance;

    beforeEach(() => {
      play = jest.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined);
    });
    afterEach(() => play.mockRestore());

    function renderNarrated(clips: [string, string][]) {
      const fixture = TestBed.createComponent(SlideDeckPlayerComponent);
      fixture.componentRef.setInput('deck', narrated);
      fixture.componentRef.setInput('narration', new Map(clips));
      fixture.detectChanges();
      return fixture;
    }

    it('shows a narration bar for a slide that has a clip, without starting it', () => {
      const fixture = renderNarrated([['s1', '/a/s1.mp3']]);
      const el: HTMLElement = fixture.nativeElement;
      const audio = el.querySelector('audio') as HTMLAudioElement;
      expect(audio.getAttribute('src')).toBe('/a/s1.mp3');
      expect(audio.controls).toBe(false);
      expect(play).not.toHaveBeenCalled();
      const button = el.querySelector('.deck__play') as HTMLButtonElement;
      expect(button.getAttribute('aria-label')).toBe('Play narration');
      button.click();
      expect(play).toHaveBeenCalledTimes(1);
      audio.dispatchEvent(new Event('play'));
      fixture.detectChanges();
      expect(button.getAttribute('aria-label')).toBe('Pause narration');
    });

    it('starts the clip when the learner moves to a narrated slide', () => {
      const fixture = renderNarrated([
        ['s1', '/a/s1.mp3'],
        ['s2', '/a/s2.mp3'],
      ]);
      fixture.componentInstance.go(1);
      fixture.detectChanges();
      const audio = fixture.nativeElement.querySelector('audio') as HTMLAudioElement;
      expect(audio.getAttribute('src')).toBe('/a/s2.mp3');
      expect(play).toHaveBeenCalledTimes(1);
    });

    it('learners: holds Next until Coach Ray has finished the slide', () => {
      const fixture = renderNarrated([
        ['s1', '/a/s1.mp3'],
        ['s2', '/a/s2.mp3'],
      ]);
      fixture.componentRef.setInput('holdForNarration', true);
      fixture.detectChanges();
      const el: HTMLElement = fixture.nativeElement;
      const next = () => el.querySelector('.deck__btn--primary') as HTMLButtonElement;
      expect(next().disabled).toBe(true);
      expect(el.querySelector('.deck__wait')?.textContent).toContain('listen to Coach Ray');
      // Arrow keys can't skip ahead either.
      fixture.componentInstance.go(1);
      fixture.detectChanges();
      expect(el.textContent).toContain('Slide 1 of 3');
      (el.querySelector('audio') as HTMLAudioElement).dispatchEvent(new Event('ended'));
      fixture.detectChanges();
      expect(next().disabled).toBe(false);
      fixture.componentInstance.go(1);
      fixture.detectChanges();
      expect(el.textContent).toContain('Slide 2 of 3');
      // Going back to a slide already heard doesn't lock it again.
      fixture.componentInstance.go(-1);
      fixture.detectChanges();
      expect(next().disabled).toBe(false);
    });

    it('learners: a clip that fails to load does not trap them', () => {
      const fixture = renderNarrated([['s1', '/a/s1.mp3']]);
      fixture.componentRef.setInput('holdForNarration', true);
      fixture.detectChanges();
      const el: HTMLElement = fixture.nativeElement;
      (el.querySelector('audio') as HTMLAudioElement).dispatchEvent(new Event('error'));
      fixture.detectChanges();
      expect((el.querySelector('.deck__btn--primary') as HTMLButtonElement).disabled).toBe(false);
    });

    it('preview: never holds Next for narration', () => {
      const fixture = renderNarrated([['s1', '/a/s1.mp3']]);
      expect(
        (fixture.nativeElement.querySelector('.deck__btn--primary') as HTMLButtonElement).disabled,
      ).toBe(false);
    });

    it('has no player on a slide without a clip', () => {
      const fixture = renderNarrated([['s1', '/a/s1.mp3']]);
      fixture.componentInstance.go(1);
      fixture.detectChanges();
      expect(fixture.nativeElement.querySelector('audio')).toBeNull();
      expect(play).not.toHaveBeenCalled();
    });

    it('shows the script as the caption until the learner turns captions off', () => {
      const fixture = renderNarrated([['s1', '/a/s1.mp3']]);
      const el: HTMLElement = fixture.nativeElement;
      expect(el.querySelector('.deck__script')?.textContent).toContain('Belt on, every time.');
      const toggle = el.querySelector('.deck__cc') as HTMLButtonElement;
      expect(toggle.getAttribute('aria-pressed')).toBe('true');
      toggle.click();
      fixture.detectChanges();
      expect(el.querySelector('.deck__script')).toBeNull();
      expect(toggle.getAttribute('aria-pressed')).toBe('false');
    });
  });

  it('shows one progress tick per slide', () => {
    const fixture = render();
    const ticks = fixture.nativeElement.querySelectorAll('.deck__progress i');
    expect(ticks.length).toBe(2);
    expect(ticks[0].className).toContain('is-current');
  });

  describe('picture beside text', () => {
    const split: Deck = {
      format: 1,
      slides: [
        {
          id: 's1',
          title: 'Mast',
          layout: 'media_right',
          blocks: [
            { type: 'bullets', id: 'b1', items: ['Forks carry the load.'] },
            { type: 'picture', id: 'p1', assetRef: 'asset:1', alt: 'Mast' },
          ],
        },
      ],
    };

    it('gives the picture its own half of the frame and keeps the text in the other', () => {
      const fixture = TestBed.createComponent(SlideDeckPlayerComponent);
      fixture.componentRef.setInput('deck', split);
      fixture.componentRef.setInput('pictures', new Map([['asset:1', '/p/1.jpg']]));
      fixture.detectChanges();
      const el: HTMLElement = fixture.nativeElement;
      expect(el.querySelector('.slide__hero img')?.getAttribute('src')).toBe('/p/1.jpg');
      expect(el.querySelector('.slide__main img')).toBeNull();
      expect(el.querySelector('.slide__main')?.textContent).toContain('Forks carry the load.');
    });
  });

  describe('uploaded video', () => {
    const withMedia: Deck = {
      format: 1,
      slides: [
        {
          id: 's1',
          title: 'Rear steering',
          blocks: [
            { type: 'text', id: 't1', text: 'The tail swings wide.' },
            { type: 'picture', id: 'p1', assetRef: 'asset:1', alt: 'Tail swing' },
          ],
        },
        { id: 's2', title: 'Parking', blocks: [{ type: 'text', id: 't2', text: 'Forks down.' }] },
        { id: 's3', title: 'No video', blocks: [] },
      ],
    };
    let play: jest.SpyInstance;

    beforeEach(() => {
      play = jest.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined);
    });
    afterEach(() => play.mockRestore());

    function renderClips() {
      const fixture = TestBed.createComponent(SlideDeckPlayerComponent);
      fixture.componentRef.setInput('deck', withMedia);
      fixture.componentRef.setInput('pictures', new Map([['asset:1', '/p/1.jpg']]));
      fixture.componentRef.setInput(
        'clips',
        new Map([
          ['s1', '/v/s1.mp4'],
          ['s2', '/v/s2.mp4'],
        ]),
      );
      fixture.detectChanges();
      return fixture;
    }

    it("plays in place of the slide's picture, muted and moving", () => {
      const el: HTMLElement = renderClips().nativeElement;
      const video = el.querySelector('video') as HTMLVideoElement;
      expect(video.getAttribute('src')).toBe('/v/s1.mp4');
      expect(video.controls).toBe(true);
      expect(el.querySelector('img')).toBeNull();
      expect(el.textContent).toContain('The tail swings wide.');
      video.dispatchEvent(new Event('loadedmetadata'));
      expect(video.muted).toBe(true);
      expect(play).toHaveBeenCalledTimes(1);
    });

    it('comes after the text on a slide with no picture, and only on its own slide', () => {
      const fixture = renderClips();
      fixture.componentInstance.go(1);
      fixture.detectChanges();
      const el: HTMLElement = fixture.nativeElement;
      expect(el.querySelector('video')?.getAttribute('src')).toBe('/v/s2.mp4');
      expect(el.textContent).toContain('Forks down.');
      fixture.componentInstance.go(1);
      fixture.detectChanges();
      expect(el.querySelector('video')).toBeNull();
    });
  });

  it('preview: grades a question in the browser and holds Next until it is right', async () => {
    const fixture = TestBed.createComponent(SlideDeckPlayerComponent);
    fixture.componentRef.setInput('deck', {
      format: 1,
      slides: [
        {
          id: 's1',
          title: 'Check',
          blocks: [
            {
              type: 'question',
              id: 'q1',
              prompt: 'First step?',
              choices: [
                { id: 'a', text: 'Lock it out' },
                { id: 'b', text: 'Open it' },
              ],
              correct: ['a'],
              explain: 'Energy first.',
              xp: 10,
            },
          ],
        },
        { id: 's2', title: 'Next', blocks: [] },
      ],
    } satisfies Deck);
    fixture.detectChanges();
    const el: HTMLElement = fixture.nativeElement;
    const next = () =>
      Array.from(el.querySelectorAll('button')).find((b) =>
        b.textContent?.includes('Next'),
      ) as HTMLButtonElement;
    const answer = async (index: number) => {
      el.querySelectorAll('input')[index].dispatchEvent(new Event('change'));
      fixture.detectChanges();
      (
        Array.from(el.querySelectorAll('button')).find((b) =>
          b.textContent?.includes('Check my answer'),
        ) as HTMLButtonElement
      ).click();
      await fixture.whenStable();
      fixture.detectChanges();
    };
    expect(next().disabled).toBe(true);
    expect(el.textContent).toContain('Answer the question to carry on.');

    await answer(1);
    expect(el.textContent).toContain('Not quite');
    expect(next().disabled).toBe(true);

    await answer(0);
    expect(el.textContent).toContain('That’s it!');
    expect(el.textContent).toContain('Energy first.');
    expect(el.textContent).not.toContain('XP earned');
    expect(next().disabled).toBe(false);
  });
});
