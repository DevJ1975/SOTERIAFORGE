import { TestBed } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { BuilderApi, LearningApi } from '@assurance/lms-core';
import { SlidesLessonComponent } from './slides-lesson.component';

describe('SlidesLessonComponent', () => {
  const builder = { published: jest.fn() };
  const learning = { assetUrl: jest.fn() };

  async function render() {
    TestBed.configureTestingModule({
      imports: [SlidesLessonComponent],
      providers: [
        { provide: BuilderApi, useValue: builder },
        { provide: LearningApi, useValue: learning },
      ],
    });
    const fixture = TestBed.createComponent(SlidesLessonComponent);
    fixture.componentRef.setInput('lessonId', 'l1');
    fixture.detectChanges();
    // The deck, then its picture URLs, arrive one after the other.
    for (let i = 0; i < 3; i++) {
      await fixture.whenStable();
      fixture.detectChanges();
    }
    return fixture;
  }

  beforeEach(() => {
    builder.published.mockReset();
    learning.assetUrl.mockReset();
  });

  it('plays the published deck with its pictures and finishes', async () => {
    builder.published.mockResolvedValue({
      lessonId: 'l1',
      version: 1,
      deck: {
        format: 1,
        slides: [
          {
            id: 's1',
            title: 'Lock it out',
            blocks: [
              {
                type: 'picture',
                id: 'p1',
                assetRef: 'asset:7d1b8a52-55a5-4a8e-9a37-0d7a3f9e2b11',
                alt: 'A locked breaker',
              },
            ],
          },
        ],
      },
    });
    learning.assetUrl.mockResolvedValue({ url: 'https://cdn.example/p.jpg', expiresIn: 300 });
    const fixture = await render();
    const el: HTMLElement = fixture.nativeElement;
    expect(learning.assetUrl).toHaveBeenCalledWith('7d1b8a52-55a5-4a8e-9a37-0d7a3f9e2b11');
    expect(el.querySelector('img')?.getAttribute('src')).toBe('https://cdn.example/p.jpg');
    let done = false;
    fixture.componentInstance.finished.subscribe(() => (done = true));
    (
      Array.from(el.querySelectorAll('button')).find((b) =>
        b.textContent?.includes("I've finished"),
      ) as HTMLButtonElement
    ).click();
    expect(done).toBe(true);
  });

  it('says so when nothing is published yet', async () => {
    builder.published.mockRejectedValue(new HttpErrorResponse({ status: 404 }));
    const fixture = await render();
    expect(fixture.nativeElement.textContent).toContain("aren't published yet");
  });
});
