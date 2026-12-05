import { TestBed } from '@angular/core/testing';
import { CoachApi } from './coach-api';
import { OtisComponent, type OtisMood } from './otis.component';
import { TutorChatComponent } from './tutor-chat.component';

describe('Otis', () => {
  function render(mood: OtisMood) {
    const fixture = TestBed.createComponent(OtisComponent);
    fixture.componentRef.setInput('mood', mood);
    fixture.componentRef.setInput('size', 64);
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  it('is decorative and sized by its input', () => {
    const el = render('idle');
    expect(el.getAttribute('aria-hidden')).toBe('true');
    expect(el.style.width).toBe('64px');
    expect(el.querySelector('svg')).not.toBeNull();
  });

  it('changes colour with his mood', () => {
    const antenna = (el: HTMLElement) =>
      el.querySelector('circle[r="8"]')?.getAttribute('fill') ?? '';
    expect(antenna(render('idle'))).toBe('#22C9E0');
    expect(antenna(render('alert'))).toBe('#F5B82E');
    expect(antenna(render('warn'))).toBe('#FF5A3C');
  });

  it('draws mood-specific eyes', () => {
    expect(render('happy').querySelector('path[d^="M68 90"]')).not.toBeNull();
    expect(render('warn').querySelector('path[d^="M66 80"]')).not.toBeNull();
  });
});

describe('Tutor chat as Otis', () => {
  const api = { courses: jest.fn(), profiles: jest.fn(), askStream: jest.fn(), rate: jest.fn() };

  beforeEach(() => {
    api.courses.mockReset().mockResolvedValue([]);
    api.profiles.mockReset().mockResolvedValue([]);
    api.rate.mockReset().mockResolvedValue(undefined);
    TestBed.configureTestingModule({
      imports: [TutorChatComponent],
      providers: [{ provide: CoachApi, useValue: api }],
    });
  });

  async function ask(answer: object) {
    api.askStream.mockReset().mockResolvedValue(answer);
    const fixture = TestBed.createComponent(TutorChatComponent);
    fixture.componentRef.setInput('tenantId', 'acme');
    fixture.componentRef.setInput('uid', 'learner');
    fixture.componentRef.setInput('courseId', 'c1');
    fixture.detectChanges();
    await fixture.whenStable();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Your safety tutor');
    const input = el.querySelector('.tutor-chat__input') as HTMLInputElement;
    input.value = 'Question';
    input.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    (el.querySelector('.tutor-chat__send-btn') as HTMLButtonElement).click();
    await fixture.whenStable();
    fixture.detectChanges();
    return el;
  }

  it('looks pleased after an answer', async () => {
    const el = await ask({ answer: 'Sound the horn.', citations: [], abstained: false });
    expect(el.querySelector('.tutor-chat__otis-status')?.textContent).toContain('Here you go');
  });

  it('says so when he could not answer from the sources', async () => {
    const el = await ask({ answer: 'Not in the sources.', citations: [], abstained: true });
    expect(el.querySelector('.tutor-chat__otis-status')?.textContent).toContain("couldn't answer");
  });
});

describe('Talking to Otis', () => {
  const api = { courses: jest.fn(), profiles: jest.fn(), askStream: jest.fn(), rate: jest.fn() };
  let recognition: {
    start: jest.Mock;
    stop: jest.Mock;
    onresult: ((e: unknown) => void) | null;
    onend: (() => void) | null;
    onerror: ((e: { error: string }) => void) | null;
    lang?: string;
  };
  const spoken: string[] = [];
  const g = globalThis as Record<string, unknown>;

  beforeEach(() => {
    spoken.length = 0;
    g['SpeechRecognition'] = jest.fn(() => {
      recognition = {
        start: jest.fn(),
        stop: jest.fn(),
        onresult: null,
        onend: null,
        onerror: null,
      };
      return recognition;
    });
    g['SpeechSynthesisUtterance'] = jest.fn((text: string) => ({ text }));
    g['speechSynthesis'] = {
      speak: jest.fn((u: { text: string }) => spoken.push(u.text)),
      cancel: jest.fn(),
    };
    api.courses.mockReset().mockResolvedValue([]);
    api.profiles.mockReset().mockResolvedValue([]);
    api.askStream
      .mockReset()
      .mockResolvedValue({ answer: 'Sound the horn.', citations: [], abstained: false });
    TestBed.configureTestingModule({
      imports: [TutorChatComponent],
      providers: [{ provide: CoachApi, useValue: api }],
    });
  });

  afterEach(() => {
    delete g['SpeechRecognition'];
    delete g['SpeechSynthesisUtterance'];
    delete g['speechSynthesis'];
  });

  it('asks a spoken question and reads the answer back', async () => {
    const fixture = TestBed.createComponent(TutorChatComponent);
    fixture.componentRef.setInput('tenantId', 'acme');
    fixture.componentRef.setInput('uid', 'learner');
    fixture.componentRef.setInput('courseId', 'c1');
    fixture.detectChanges();
    await fixture.whenStable();
    const el = fixture.nativeElement as HTMLElement;
    const mic = el.querySelector('.tutor-chat__mic') as HTMLButtonElement;
    mic.click();
    fixture.detectChanges();
    expect(recognition.start).toHaveBeenCalled();
    expect(el.querySelector('.tutor-chat__otis-status')?.textContent).toContain('listening');
    recognition.onresult?.({
      resultIndex: 0,
      results: [{ isFinal: true, 0: { transcript: 'Do I honk at intersections?' } }],
    });
    recognition.onend?.();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(api.askStream.mock.calls[0][0]).toMatchObject({
      question: 'Do I honk at intersections?',
      courseId: 'c1',
    });
    expect(spoken).toEqual(['Sound the horn.']);
  });

  it('hides the mic where the browser cannot listen', async () => {
    delete g['SpeechRecognition'];
    const fixture = TestBed.createComponent(TutorChatComponent);
    fixture.componentRef.setInput('tenantId', 'acme');
    fixture.componentRef.setInput('uid', 'learner');
    fixture.componentRef.setInput('courseId', 'c1');
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('.tutor-chat__mic')).toBeNull();
  });
});
