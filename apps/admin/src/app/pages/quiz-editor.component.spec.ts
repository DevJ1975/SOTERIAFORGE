import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { AuthoringApi } from '@assurance/lms-core';
import { QuizEditorComponent } from './quiz-editor.component';

const sampleQuiz = {
  id: 'quiz-1',
  title: 'Sample Quiz',
  questions: [
    {
      id: 'q1',
      type: 'mcq' as const,
      prompt: 'Which?',
      points: 1,
      options: [{ id: 'o1', text: 'A', isCorrect: true }],
      answerKey: [],
    },
  ],
  passThreshold: 70,
  maxAttempts: 3,
  drawCount: 15,
  createdAt: '2026-10-01T00:00:00Z',
  updatedAt: '2026-10-01T00:00:00Z',
};

describe('QuizEditorComponent', () => {
  const api = {
    quiz: jest.fn(),
    updateQuiz: jest.fn(),
    uploadAsset: jest.fn(),
    assetUrl: jest.fn(),
  };

  async function render() {
    const fixture = TestBed.createComponent(QuizEditorComponent);
    fixture.componentRef.setInput('id', 'quiz-1');
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    return fixture;
  }

  beforeEach(async () => {
    jest.resetAllMocks();
    api.quiz.mockResolvedValue(sampleQuiz);
    api.updateQuiz.mockImplementation(async (_id: string, patch: object) => ({
      ...sampleQuiz,
      ...patch,
    }));
    await TestBed.configureTestingModule({
      imports: [QuizEditorComponent],
      providers: [provideRouter([]), { provide: AuthoringApi, useValue: api }],
    }).compileComponents();
  });

  it('renders the back link, title, question form and save button', async () => {
    const fixture = await render();
    const text = fixture.nativeElement.textContent;
    expect(api.quiz).toHaveBeenCalledWith('quiz-1');
    expect(text).toContain('Back to Quizzes');
    expect(text).toContain('Sample Quiz');
    expect(text).toContain('Add Question');
    expect(text).toContain('Save Quiz');
    expect(text).toContain('Which?');
  });

  it('saves the questions and settings through the API', async () => {
    const fixture = await render();
    await fixture.componentInstance['saveQuiz']();
    expect(api.updateQuiz).toHaveBeenCalledWith('quiz-1', {
      title: 'Sample Quiz',
      questions: sampleQuiz.questions,
      passThreshold: 70,
      maxAttempts: 3,
      drawCount: 15,
    });
  });

  it('saves just the settings from the settings panel', async () => {
    const fixture = await render();
    fixture.componentInstance['editPassThreshold'] = 85;
    fixture.componentInstance['editMaxAttempts'] = null;
    fixture.componentInstance['editDrawCount'] = null;
    await fixture.componentInstance['saveSettings']();
    expect(api.updateQuiz).toHaveBeenCalledWith('quiz-1', {
      passThreshold: 85,
      maxAttempts: null,
      drawCount: null,
    });
  });

  it('shows the API validation message when saving fails', async () => {
    api.updateQuiz.mockRejectedValue(new Error('nope'));
    const fixture = await render();
    await fixture.componentInstance['saveQuiz']();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Failed to save quiz');
  });

  it('adds a photo answer by pasting a link, and saves it with its description', async () => {
    const fixture = await render();
    const el: HTMLElement = fixture.nativeElement;
    // The second media field on the card is the clip; the third is option 1's picture.
    const pastes = el.querySelectorAll<HTMLInputElement>('.qm__paste');
    pastes[2].value = 'https://cdn.example.com/glove.jpg';
    pastes[2].dispatchEvent(new Event('change'));
    fixture.detectChanges();
    const alt = el.querySelector<HTMLInputElement>('.qm__alt') as HTMLInputElement;
    alt.value = 'Thick green rubber glove';
    alt.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    (fixture.componentInstance as unknown as { saveQuiz(): Promise<void> }).saveQuiz();
    await fixture.whenStable();
    const saved = api.updateQuiz.mock.calls[0][1].questions[0];
    expect(saved.options[0].image).toEqual({
      src: 'https://cdn.example.com/glove.jpg',
      alt: 'Thick green rubber glove',
    });
  });

  it('refuses a pasted link that is not an upload or https', async () => {
    const fixture = await render();
    const el: HTMLElement = fixture.nativeElement;
    const paste = el.querySelectorAll<HTMLInputElement>('.qm__paste')[0];
    paste.value = 'javascript:alert(1)';
    paste.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    expect(el.textContent).toContain('Use an uploaded file');
    expect(el.querySelector('.qm__alt')).toBeNull();
  });

  it('will not save a picture without a description', async () => {
    api.quiz.mockResolvedValue({
      ...sampleQuiz,
      questions: [{ ...sampleQuiz.questions[0], image: { src: 'https://cdn/x.jpg', alt: ' ' } }],
    });
    const fixture = await render();
    await (fixture.componentInstance as unknown as { saveQuiz(): Promise<void> }).saveQuiz();
    fixture.detectChanges();
    expect(api.updateQuiz).not.toHaveBeenCalled();
    expect(fixture.nativeElement.textContent).toContain('every picture needs a description');
  });
});
