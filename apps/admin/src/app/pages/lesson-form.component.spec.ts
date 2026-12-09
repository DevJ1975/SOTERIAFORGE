import { AuthoringApi, type ApiLesson } from '@assurance/lms-core';
import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectorRef } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { LessonFormComponent, parseScenario } from './lesson-form.component';

function lesson(extra: Partial<ApiLesson> = {}): ApiLesson {
  return {
    id: 'l1',
    courseId: 'c1',
    moduleId: 'm1',
    moduleTitle: 'M',
    moduleLabel: '',
    title: 'Intro',
    order: 0,
    contentType: 'video',
    assetRef: '',
    externalUrl: 'https://youtu.be/a',
    scormVersion: '',
    estimatedMinutes: 4,
    xpReward: 10,
    standardsManaged: false,
    transcript: '',
    frameworkTags: ['nist'],
    keyPoints: [{ title: 'Why', body: 'Because' }],
    quiz: null,
    progress: null,
    ...extra,
  };
}

describe('LessonFormComponent', () => {
  const api = {
    uploadAsset: jest.fn(),
    lessonScenario: jest.fn(),
    saveLessonScenario: jest.fn(),
    removeLessonScenario: jest.fn(),
  };

  function setup(existing: ApiLesson | null = null) {
    TestBed.configureTestingModule({
      imports: [LessonFormComponent],
      providers: [{ provide: AuthoringApi, useValue: api }],
    });
    const fixture = TestBed.createComponent(LessonFormComponent);
    fixture.componentRef.setInput('lesson', existing);
    fixture.componentRef.setInput('quizOptions', [{ label: 'Quiz one', value: 'q1' }]);
    fixture.componentRef.setInput('gameOptions', [{ label: 'Game one', value: 'g1' }]);
    const saved: unknown[] = [];
    fixture.componentInstance.saved.subscribe((v) => saved.push(v));
    fixture.detectChanges();
    // Protected members are reached by name; `any` keeps the calls terse.
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const cmp = fixture.componentInstance as unknown as Record<string, any>;
    return { fixture, saved, cmp };
  }

  beforeEach(() => jest.resetAllMocks());

  it('emits a trimmed video lesson with tags and key points', () => {
    const { saved, cmp } = setup();
    cmp['title'] = ' Welcome ';
    cmp['externalUrl'] = ' https://youtu.be/x ';
    cmp['estimatedMinutes'] = 3.9;
    cmp['frameworkTags'] = 'nist, , csf';
    cmp['addKeyPoint']();
    cmp['setKeyPoint'](0, 'title', 'Remember');
    cmp['addKeyPoint']();
    cmp['save']();
    expect(saved).toEqual([
      {
        title: 'Welcome',
        contentType: 'video',
        estimatedMinutes: 3,
        xpReward: 0,
        frameworkTags: ['nist', 'csf'],
        keyPoints: [{ title: 'Remember', body: '' }],
        transcript: '',
        quizId: null,
        assetRef: '',
        externalUrl: 'https://youtu.be/x',
      },
    ]);
  });

  it('needs a quiz for quiz lessons and a game for game lessons', () => {
    const { saved, cmp } = setup();
    cmp['title'] = 'T';
    cmp['contentType'] = 'quiz';
    expect(cmp['canSave']()).toBe(false);
    cmp['quizId'] = 'q1';
    expect(cmp['canSave']()).toBe(true);
    cmp['save']();
    expect(saved[0]).toMatchObject({ contentType: 'quiz', quizId: 'q1', assetRef: '' });

    cmp['contentType'] = 'game';
    cmp['quizId'] = null;
    expect(cmp['canSave']()).toBe(false);
    cmp['gameId'] = 'g1';
    cmp['save']();
    expect(saved[1]).toMatchObject({ contentType: 'game', assetRef: 'g1', quizId: null });
  });

  it('loads an existing lesson into the form', () => {
    const { cmp } = setup(lesson({ transcript: 'Hello and welcome.' }));
    expect(cmp['title']).toBe('Intro');
    expect(cmp['transcript']).toBe('Hello and welcome.');
    expect(cmp['frameworkTags']).toBe('nist');
    expect(cmp['keyPoints']()).toEqual([{ title: 'Why', body: 'Because' }]);
  });

  it('sends metadata only for package-managed lessons', () => {
    const { saved, cmp } = setup(lesson({ contentType: 'scorm', standardsManaged: true }));
    cmp['title'] = 'Renamed';
    cmp['save']();
    const payload = saved[0] as Record<string, unknown>;
    expect(payload['title']).toBe('Renamed');
    expect(payload).not.toHaveProperty('contentType');
    expect(payload).not.toHaveProperty('assetRef');
    expect(payload).not.toHaveProperty('quizId');
  });

  it('uploads a video and uses the returned asset ref instead of the external URL', async () => {
    api.uploadAsset.mockResolvedValue({ assetRef: 'asset:a1' });
    const { cmp } = setup(lesson());
    const file = new File(['x'], 'clip.mp4', { type: 'video/mp4' });
    await cmp['upload']({ target: { files: [file] } } as unknown as Event);
    expect(api.uploadAsset).toHaveBeenCalledWith(file, 'clip.mp4');
    expect(cmp['assetRef']).toBe('asset:a1');
    expect(cmp['externalUrl']).toBe('');
  });

  it('shows an upload failure', async () => {
    api.uploadAsset.mockRejectedValue(new Error('too big'));
    const { fixture, cmp } = setup();
    await cmp['upload']({ target: { files: [new File(['x'], 'a.mp4')] } } as unknown as Event);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Upload failed');
  });

  it('edits and saves the transcript, also on package-managed lessons', () => {
    const { fixture, saved, cmp } = setup(lesson({ contentType: 'scorm', standardsManaged: true }));
    const box = fixture.nativeElement.querySelector('textarea[aria-label="Transcript"]');
    expect(box).not.toBeNull();
    cmp['transcript'] = '# Narration\n\nLock it out.\n';
    cmp['save']();
    expect(saved[0]).toMatchObject({ transcript: '# Narration\n\nLock it out.\n' });

    cmp['transcript'] = '   \n ';
    cmp['save']();
    expect(saved[1]).toMatchObject({ transcript: '' });
  });

  describe('simulator scenario', () => {
    const scenario = { id: 'lockout', steps: [{ id: 'a', points: 1 }] };
    const cmi5 = () => lesson({ contentType: 'cmi5', externalUrl: 'https://au.example/x' });

    it('asks to save a new simulator lesson before attaching a scenario', () => {
      const { fixture, cmp } = setup();
      cmp['contentType'] = 'unity';
      fixture.componentRef.injector.get(ChangeDetectorRef).markForCheck();
      fixture.detectChanges();
      expect(fixture.nativeElement.textContent).toContain(
        'Save this lesson as a unity lesson first',
      );
      expect(
        fixture.nativeElement.querySelector('[aria-label="Simulator scenario JSON"]'),
      ).toBeNull();
      expect(api.lessonScenario).not.toHaveBeenCalled();
    });

    it('hides the scenario editor for other lesson types', () => {
      const { fixture } = setup(lesson());
      expect(fixture.nativeElement.textContent).not.toContain('Simulator scenario');
      expect(api.lessonScenario).not.toHaveBeenCalled();
    });

    it('loads the attached scenario of a cmi5 lesson', async () => {
      api.lessonScenario.mockResolvedValue({ scenario, presentation: null });
      const { fixture, cmp } = setup(cmi5());
      await fixture.whenStable();
      fixture.detectChanges();
      expect(api.lessonScenario).toHaveBeenCalledWith('l1');
      expect(JSON.parse(cmp['scenarioText']())).toEqual(scenario);
      expect(fixture.nativeElement.textContent).toContain('A scenario is attached');
      expect(fixture.nativeElement.textContent).toContain('Remove scenario');
    });

    it('keeps the presentation when there is one', async () => {
      const presentation = { en: { steps: { a: 'Apply the lock' } } };
      api.lessonScenario.mockResolvedValue({ scenario, presentation });
      api.saveLessonScenario.mockResolvedValue(undefined);
      const { fixture, cmp } = setup(cmi5());
      await fixture.whenStable();
      expect(JSON.parse(cmp['scenarioText']())).toEqual({ scenario, presentation });
      await cmp['saveScenario']();
      expect(api.saveLessonScenario).toHaveBeenCalledWith('l1', { scenario, presentation });
    });

    it('saves a pasted scenario and reports it', async () => {
      api.lessonScenario.mockResolvedValue(null);
      api.saveLessonScenario.mockResolvedValue(undefined);
      const { fixture, cmp } = setup(cmi5());
      await fixture.whenStable();
      fixture.detectChanges();
      expect(fixture.nativeElement.textContent).toContain('No scenario yet');
      cmp['scenarioText'].set(JSON.stringify(scenario));
      await cmp['saveScenario']();
      fixture.detectChanges();
      expect(api.saveLessonScenario).toHaveBeenCalledWith('l1', { scenario, presentation: null });
      expect(cmp['scenarioAttached']()).toBe(true);
      expect(fixture.nativeElement.textContent).toContain('Scenario saved.');
    });

    it('refuses invalid JSON locally and shows the server validation error', async () => {
      api.lessonScenario.mockResolvedValue(null);
      const { fixture, cmp } = setup(cmi5());
      await fixture.whenStable();
      cmp['scenarioText'].set('{ not json');
      await cmp['saveScenario']();
      expect(api.saveLessonScenario).not.toHaveBeenCalled();
      expect(cmp['scenarioError']()).toBe('The scenario is not valid JSON.');

      api.saveLessonScenario.mockRejectedValue(
        new HttpErrorResponse({ status: 400, error: { steps: ['step a depends on itself'] } }),
      );
      cmp['scenarioText'].set(JSON.stringify(scenario));
      await cmp['saveScenario']();
      fixture.detectChanges();
      expect(fixture.nativeElement.textContent).toContain('steps: step a depends on itself');
      expect(cmp['scenarioAttached']()).toBe(false);
    });

    it('loads a scenario file into the editor', async () => {
      api.lessonScenario.mockResolvedValue(null);
      const { fixture, cmp } = setup(cmi5());
      await fixture.whenStable();
      const file = { text: () => Promise.resolve(JSON.stringify(scenario)) } as unknown as File;
      await cmp['loadScenarioFile']({ target: { files: [file] } } as unknown as Event);
      expect(JSON.parse(cmp['scenarioText']())).toEqual(scenario);
      expect(cmp['scenarioError']()).toBeNull();
      expect(api.saveLessonScenario).not.toHaveBeenCalled();
    });

    it('removes the scenario', async () => {
      api.lessonScenario.mockResolvedValue({ scenario, presentation: null });
      api.removeLessonScenario.mockResolvedValue(undefined);
      const { fixture, cmp } = setup(cmi5());
      await fixture.whenStable();
      await cmp['removeScenario']();
      expect(api.removeLessonScenario).toHaveBeenCalledWith('l1');
      expect(cmp['scenarioAttached']()).toBe(false);
      expect(cmp['scenarioText']()).toBe('');
    });

    it('is not offered on package-managed lessons', () => {
      const { fixture } = setup(lesson({ contentType: 'cmi5', standardsManaged: true }));
      expect(fixture.nativeElement.textContent).not.toContain('Simulator scenario');
      expect(api.lessonScenario).not.toHaveBeenCalled();
    });
  });
});

describe('parseScenario', () => {
  it('takes a bare scenario or the {scenario, presentation} wrapper', () => {
    expect(parseScenario('{"id":"s","steps":[]}')).toEqual({
      scenario: { id: 's', steps: [] },
      presentation: null,
    });
    expect(parseScenario('{"scenario":{"id":"s"},"presentation":{"en":{}}}')).toEqual({
      scenario: { id: 's' },
      presentation: { en: {} },
    });
    expect(parseScenario('{"scenario":{"id":"s"}}')).toEqual({
      scenario: { id: 's' },
      presentation: null,
    });
  });

  it('explains what is wrong', () => {
    expect(parseScenario('nope')).toBe('The scenario is not valid JSON.');
    expect(parseScenario('[1]')).toBe('The scenario must be a JSON object.');
    expect(parseScenario('{"scenario":3}')).toBe('"scenario" must be a JSON object.');
    expect(parseScenario('{"scenario":{},"presentation":[]}')).toBe(
      '"presentation" must be a JSON object.',
    );
  });
});
