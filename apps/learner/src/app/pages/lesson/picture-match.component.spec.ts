import { ComponentFixture, TestBed } from '@angular/core/testing';
import { PictureMatchComponent } from './picture-match.component';

describe('PictureMatchComponent', () => {
  let fixture: ComponentFixture<PictureMatchComponent>;
  let changes: Array<{ left: string; right: string }>;
  const el = (): HTMLElement => fixture.nativeElement;

  beforeEach(() => {
    changes = [];
    fixture = TestBed.createComponent(PictureMatchComponent);
    fixture.componentRef.setInput('questionId', 'signs');
    fixture.componentRef.setInput('left', ['Flame', 'Skull']);
    fixture.componentRef.setInput('right', ['Toxic', 'Flammable']);
    fixture.componentRef.setInput('pictures', {
      Flame: { url: 'https://x/flame.png', alt: 'Pictogram: a flame' },
      Skull: { url: 'https://x/skull.png', alt: 'Pictogram: skull and crossbones' },
    });
    fixture.componentInstance.changed.subscribe((c) => changes.push(c));
    fixture.detectChanges();
  });

  it('shows each photo with its description and an empty slot', () => {
    const imgs = el().querySelectorAll<HTMLImageElement>('.pm__photo-img');
    expect([...imgs].map((i) => i.alt)).toEqual([
      'Pictogram: a flame',
      'Pictogram: skull and crossbones',
    ]);
    expect(el().querySelectorAll('.pm__slot--filled')).toHaveLength(0);
  });

  it('tap a word, then tap a picture: no dragging needed', () => {
    el().querySelectorAll<HTMLButtonElement>('.pm__tile')[0].click(); // Toxic
    fixture.detectChanges();
    expect(el().querySelector('.pm__tile')?.getAttribute('aria-pressed')).toBe('true');
    el().querySelectorAll<HTMLButtonElement>('.pm__target')[1].click(); // Skull
    expect(changes).toEqual([{ left: 'Skull', right: 'Toxic' }]);
  });

  it('a word dropped on a photo matches them', () => {
    const photo = el().querySelectorAll<HTMLElement>('.pm__photo')[0];
    const data = { getData: () => 'Flammable' };
    const drop = new Event('drop') as Event & { dataTransfer: unknown };
    drop.dataTransfer = data;
    photo.dispatchEvent(drop);
    expect(changes).toEqual([{ left: 'Flame', right: 'Flammable' }]);
  });

  it('ignores a drop of something that is not one of the words', () => {
    const photo = el().querySelectorAll<HTMLElement>('.pm__photo')[0];
    const drop = new Event('drop') as Event & { dataTransfer: unknown };
    drop.dataTransfer = { getData: () => 'https://evil.example' };
    photo.dispatchEvent(drop);
    expect(changes).toEqual([]);
  });

  it('says what each picture holds for screen readers, and can be emptied', () => {
    fixture.componentRef.setInput('value', { Flame: 'Flammable' });
    fixture.detectChanges();
    const target = el().querySelectorAll('.pm__target')[0];
    expect(target.getAttribute('aria-label')).toBe(
      'Picture 1: Pictogram: a flame. Matched with Flammable.',
    );
    (el().querySelector<HTMLButtonElement>('.pm__clear') as HTMLButtonElement).click();
    expect(changes).toEqual([{ left: 'Flame', right: '' }]);
  });
});
