import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { LearningApi, type ApiLessonQuiz, type ApiQuestion } from '@assurance/lms-core';
import { SfxService } from '@assurance/sfx';
import { KnowledgeCheckComponent } from './knowledge-check.component';

/** Picture questions, picture answers, photo matching and the Listen button: for the
 * many Forge learners who read little or not at all. */
describe('KnowledgeCheckComponent pictures and read-aloud', () => {
  let api: { check: jest.Mock; assetUrl: jest.Mock };
  let fixture: ComponentFixture<KnowledgeCheckComponent>;
  const el = (): HTMLElement => fixture.nativeElement;
  const click = (sel: string, i = 0): void => {
    (el().querySelectorAll(sel)[i] as HTMLElement).click();
    fixture.detectChanges();
  };
  const flush = async (): Promise<void> => {
    await fixture.whenStable();
    fixture.detectChanges();
  };
  const matching: ApiQuestion = {
    id: 'mat',
    type: 'matching',
    prompt: 'Match',
    points: 1,
    options: [],
    matching: { left: ['Spring', 'Battery'], right: ['Electrical', 'Mechanical'] },
  };

  function quiz(questions: ApiQuestion[]): ApiLessonQuiz {
    return {
      id: 'quiz',
      title: 'Check',
      mode: 'check',
      passThreshold: 70,
      maxAttempts: null,
      questions,
      answered: {},
    };
  }
  function create(q: ApiLessonQuiz): void {
    fixture = TestBed.createComponent(KnowledgeCheckComponent);
    fixture.componentRef.setInput('lessonId', 'les-1');
    fixture.componentRef.setInput('quiz', q);
    fixture.detectChanges();
  }

  beforeEach(() => {
    api = {
      check: jest.fn(),
      assetUrl: jest.fn((id: string) =>
        Promise.resolve({ url: `https://signed/${id}`, expiresIn: 60 }),
      ),
    };
    TestBed.configureTestingModule({
      imports: [KnowledgeCheckComponent],
      providers: [
        provideRouter([]),
        { provide: LearningApi, useValue: api },
        {
          provide: SfxService,
          useValue: { play: jest.fn(), playStreak: jest.fn(), preload: jest.fn(), panFor: () => 0 },
        },
      ],
    });
  });

  const GLOVE = 'asset:00000000-0000-4000-8000-000000000001';
  const DRUM = 'asset:00000000-0000-4000-8000-000000000002';
  const pictureQ: ApiQuestion = {
    id: 'pic',
    type: 'mcq',
    prompt: 'Which glove goes with this drum?',
    points: 1,
    image: { src: DRUM, alt: 'A blue drum of acid' },
    options: [
      { id: 'a', text: '', image: { src: GLOVE, alt: 'Thick green rubber glove' } },
      {
        id: 'b',
        text: 'Cotton glove',
        image: { src: 'https://cdn/cotton.jpg', alt: 'Thin cotton glove' },
      },
    ],
  };

  it('shows the question photo and picture answers once their links arrive', async () => {
    create(quiz([pictureQ]));
    for (let i = 0; i < 5; i++) await Promise.resolve(); // the signed links arrive
    await flush();
    const qimg = el().querySelector<HTMLImageElement>('.kc__qimg');
    expect(qimg?.src).toBe(`https://signed/${DRUM.slice(6)}`);
    expect(qimg?.alt).toBe('A blue drum of acid');
    expect(el().querySelector('.kc__options--pictures')).not.toBeNull();
    const imgs = el().querySelectorAll<HTMLImageElement>('.kc__optimg');
    // A picture with no words carries the answer's name; one with words is decorative.
    expect(imgs[0].alt).toBe('Thick green rubber glove');
    expect(imgs[1].alt).toBe('');
    expect(imgs[1].src).toBe('https://cdn/cotton.jpg');
  });

  it('a picture answer is chosen and sent like any other', async () => {
    api.check.mockResolvedValue({
      questionId: 'pic',
      correct: true,
      firstTry: true,
      solved: true,
      feedback: null,
      completion: null,
    });
    create(quiz([pictureQ]));
    await flush();
    click('.sf-option', 0);
    click('.kc__actions .sf-btn--primary');
    expect(api.check).toHaveBeenCalledWith('les-1', {
      questionId: 'pic',
      selectedOptionIds: ['a'],
    });
  });

  it('reads the question and each answer by letter, pictures by their description', () => {
    create(quiz([pictureQ]));
    const speech = fixture.componentInstance.speech(pictureQ);
    expect(speech).toBe(
      'Which glove goes with this drum?. A: Thick green rubber glove. B: Cotton glove',
    );
    expect(el().querySelector('assurance-read-aloud')).not.toBeNull();
  });

  it('a matching question with photos becomes photo drag-and-drop', async () => {
    const photoMatch: ApiQuestion = {
      ...matching,
      matching: {
        left: ['Spring', 'Battery'],
        right: ['Electrical', 'Mechanical'],
        images: { Spring: { src: 'https://cdn/spring.jpg', alt: 'A coiled spring' } },
      },
    };
    api.check.mockResolvedValue({
      questionId: 'mat',
      correct: true,
      firstTry: true,
      solved: true,
      feedback: null,
      completion: null,
    });
    create(quiz([photoMatch]));
    await flush();
    expect(el().querySelector('assurance-picture-match')).not.toBeNull();
    expect(el().querySelector('select')).toBeNull();
    click('.pm__tile', 1); // Mechanical
    click('.pm__target', 0); // Spring
    click('.pm__tile', 0); // Electrical
    click('.pm__target', 1); // Battery
    click('.kc__actions .sf-btn--primary');
    expect(api.check).toHaveBeenCalledWith('les-1', {
      questionId: 'mat',
      selectedOptionIds: ['Spring:Mechanical', 'Battery:Electrical'],
    });
  });
});
