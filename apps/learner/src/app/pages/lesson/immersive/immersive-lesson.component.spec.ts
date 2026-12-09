import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { TestBed } from '@angular/core/testing';
import { BuilderApi, type PublishedDeck } from '@assurance/lms-core';
import * as rules from './wasm/forge_deck_wasm.js';
import { LESSON_RULES } from './lesson-rules';
import { ImmersiveLessonComponent } from './immersive-lesson.component';

const ROOT = join(__dirname, '../../../../../../..');
rules.initSync({
  module: readFileSync(join(ROOT, 'apps/learner/public/assets/forge-deck/forge_deck_wasm_bg.wasm')),
});
// The lesson as the server hands it to learners (no hunt targets or right order).
const lesson = JSON.parse(
  rules.lessonLearner(
    readFileSync(
      join(ROOT, 'rust/forge-deck/tests/fixtures/immersive/forklift-preop.lesson.json'),
      'utf8',
    ),
  ),
);
const kit = JSON.parse(
  readFileSync(join(ROOT, 'backend/data/immersive_demo/forklift-bay.kit.json'), 'utf8'),
);
const published: PublishedDeck = { lessonId: 'l1', version: 1, deck: lesson, kits: [kit] };

describe('ImmersiveLessonComponent', () => {
  const builder = { beats: jest.fn(), answerBeat: jest.fn() };

  async function settle(fixture: { whenStable(): Promise<unknown>; detectChanges(): void }) {
    for (let i = 0; i < 3; i++) {
      await fixture.whenStable();
      fixture.detectChanges();
    }
  }

  async function render() {
    TestBed.configureTestingModule({
      imports: [ImmersiveLessonComponent],
      providers: [
        { provide: BuilderApi, useValue: builder },
        { provide: LESSON_RULES, useValue: () => Promise.resolve(rules) },
      ],
    });
    const fixture = TestBed.createComponent(ImmersiveLessonComponent);
    fixture.componentRef.setInput('lessonId', 'l1');
    fixture.componentRef.setInput('published', published);
    fixture.detectChanges();
    await settle(fixture);
    return fixture;
  }

  function button(el: HTMLElement, text: string): HTMLButtonElement {
    const b = [...el.querySelectorAll('button')].find((x) => x.textContent?.trim() === text);
    if (!b) throw new Error(`No button "${text}"`);
    return b as HTMLButtonElement;
  }

  /** Click Next until an activity shows. */
  async function toActivity(fixture: Awaited<ReturnType<typeof render>>) {
    const el = fixture.nativeElement as HTMLElement;
    for (let i = 0; i < 12 && !el.querySelector('.activity'); i++) {
      button(el, 'Next').click();
      await settle(fixture);
    }
    return el;
  }

  beforeEach(() => {
    builder.beats.mockReset().mockResolvedValue([]);
    builder.answerBeat.mockReset();
  });

  const answered = (beatId: string, kind: string) => ({
    beatId,
    kind,
    firstPassed: true,
    passed: true,
    attempts: 1,
    xpAwarded: 10,
    result: {},
    sceneId: 'preop',
    reveal: [],
  });

  it('draws each beat from the Rust plan, on the kit', async () => {
    const fixture = await render();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain(lesson.scenes[0].title);
    expect(button(el, 'Back').disabled).toBe(true);
    expect(el.querySelector('[role="progressbar"]')?.getAttribute('aria-valuenow')).not.toBe('0');
    button(el, 'Next').click();
    await settle(fixture);
    expect(el.textContent).toContain(lesson.scenes[1].title);
    expect(el.querySelectorAll('.anchor').length).toBe(kit.anchors.length);
    expect(button(el, 'Back').disabled).toBe(false);
  });

  it('asks for every spot to be opened in an inspection', async () => {
    const fixture = await render();
    const el = await toActivity(fixture);
    expect(button(el, 'Next').disabled).toBe(true);
    const spots = [...el.querySelectorAll('button.hotspot')] as HTMLButtonElement[];
    expect(spots.length).toBe(3);
    expect(button(el, 'Done').disabled).toBe(true);
    spots.forEach((b) => b.click());
    await settle(fixture);
    builder.answerBeat.mockResolvedValue(answered('preop-b3', 'inspect'));
    button(el, 'Done').click();
    await settle(fixture);
    expect(builder.answerBeat).toHaveBeenCalledWith('l1', {
      beatId: 'preop-b3',
      opened: ['hs-forks', 'hs-mast', 'hs-tires'],
    });
    expect(el.querySelector('.result')?.textContent).toContain('All spots checked');
    expect(button(el, 'Next').disabled).toBe(false);
  });

  it('holds Next on a hunt until it is answered, then shows what was missed', async () => {
    builder.beats.mockResolvedValue([answered('preop-b3', 'inspect')]);
    const fixture = await render();
    let el = await toActivity(fixture);
    button(el, 'Next').click();
    await settle(fixture);
    el = await toActivity(fixture);
    expect(el.querySelector('.prompt')?.textContent).toContain('Tap every hazard');
    expect(button(el, 'Next').disabled).toBe(true);
    // The learner copy hides the hazards themselves.
    expect(el.textContent).not.toContain('Hydraulic leak');

    const stage = el.querySelector('[data-testid="stage"]') as HTMLElement;
    stage.getBoundingClientRect = () => ({ left: 0, top: 0, width: 1000, height: 562 }) as DOMRect;
    stage.dispatchEvent(new MouseEvent('click', { clientX: 250, clientY: 281, bubbles: true }));
    await settle(fixture);
    expect(el.querySelectorAll('.mark').length).toBe(1);

    builder.answerBeat.mockResolvedValue({
      beatId: 'preop-b4',
      kind: 'hunt',
      firstPassed: false,
      passed: false,
      attempts: 1,
      xpAwarded: 0,
      result: { found: ['pallet'], missed: ['leak', 'pedestrian'] },
      sceneId: 'preop',
      reveal: [
        { type: 'callout', id: 'leak', anchor: 'forks', text: 'Hydraulic leak', tone: 'hazard' },
      ],
    });
    button(el, 'Check my answer').click();
    await settle(fixture);
    expect(builder.answerBeat).toHaveBeenCalledWith('l1', {
      beatId: 'preop-b4',
      taps: [{ x: 250, y: 500 }],
    });
    expect(el.querySelector('.result')?.textContent).toContain('You found 1 of 3');
    expect(el.textContent).toContain('Hydraulic leak');
    expect(button(el, 'Next').disabled).toBe(false);
  });

  it('lets a hunt be answered from a list of the kit places, without the scene', async () => {
    builder.beats.mockResolvedValue([answered('preop-b3', 'inspect')]);
    const fixture = await render();
    let el = await toActivity(fixture);
    button(el, 'Next').click();
    await settle(fixture);
    el = await toActivity(fixture);
    const boxes = [
      ...el.querySelectorAll('.hunt-list input[type="checkbox"]'),
    ] as HTMLInputElement[];
    expect(boxes.length).toBe(kit.anchors.length);
    boxes[0].click();
    boxes[1].click();
    boxes[1].click();
    await settle(fixture);
    const r = kit.anchors[0].region;
    builder.answerBeat.mockResolvedValue(answered('preop-b4', 'hunt'));
    button(el, 'Check my answer').click();
    await settle(fixture);
    expect(builder.answerBeat).toHaveBeenCalledWith('l1', {
      beatId: 'preop-b4',
      taps: [{ x: Math.round(r.x + r.w / 2) % 1000, y: Math.round(r.y + r.h / 2) }],
    });
  });

  it('sends a sequence in the order the learner set', async () => {
    builder.beats.mockResolvedValue([
      answered('preop-b3', 'inspect'),
      answered('preop-b4', 'hunt'),
    ]);
    const fixture = await render();
    let el = await toActivity(fixture);
    // Earlier activities were answered before: move past them to the sequence.
    for (let i = 0; i < 2; i++) {
      button(el, 'Next').click();
      await settle(fixture);
      el = await toActivity(fixture);
    }
    const first = el.querySelector('.steps li span')?.textContent ?? '';
    (el.querySelector('.steps li button[aria-label^="Move down"]') as HTMLButtonElement).click();
    await settle(fixture);
    expect(el.querySelectorAll('.steps li span')[1].textContent).toBe(first);
    builder.answerBeat.mockResolvedValue({
      beatId: 'order-b1',
      kind: 'sequence',
      firstPassed: true,
      passed: true,
      attempts: 1,
      xpAwarded: 15,
      result: {},
      sceneId: 'order',
      reveal: [],
    });
    button(el, 'Check the order').click();
    await settle(fixture);
    const sent = builder.answerBeat.mock.calls[0][1];
    expect(sent.beatId).toBe('order-b1');
    expect(sent.order[1]).toBe(
      lesson.scenes[2].beats[0].interaction.steps.find((s: { text: string }) => s.text === first)
        .id,
    );
    expect(el.querySelector('.result')?.textContent).toContain('+15 XP');
  });

  it('turns a panorama by dragging and maps taps the short way round', async () => {
    // The same lesson, with the walk-around on a 360 kit facing just east of north.
    const deck = JSON.parse(JSON.stringify(lesson));
    deck.scenes[1].stage = { kind: 'panorama', kitRef: 'kit:bay-360', mood: 'normal' };
    const pano = {
      ...kit,
      slug: 'bay-360',
      kind: 'panorama',
      cameras: [{ name: 'wide', x: 50, y: 500, zoom: 1000 }],
    };
    builder.beats.mockResolvedValue([answered('preop-b3', 'inspect')]);
    TestBed.configureTestingModule({
      imports: [ImmersiveLessonComponent],
      providers: [
        { provide: BuilderApi, useValue: builder },
        { provide: LESSON_RULES, useValue: () => Promise.resolve(rules) },
      ],
    });
    const fixture = TestBed.createComponent(ImmersiveLessonComponent);
    fixture.componentRef.setInput('lessonId', 'l1');
    fixture.componentRef.setInput('published', { ...published, deck, kits: [pano] });
    fixture.detectChanges();
    await settle(fixture);
    let el = await toActivity(fixture);
    button(el, 'Next').click();
    await settle(fixture);
    el = await toActivity(fixture);
    expect(el.querySelector('.pano')).not.toBeNull();
    // Anchors far round the back (about 600 to 800 of 1000) are out of view.
    expect(el.querySelectorAll('.pano .anchor').length).toBeLessThan(pano.anchors.length);

    const stage = el.querySelector('[data-testid="stage"]') as HTMLElement;
    stage.getBoundingClientRect = () => ({ left: 0, top: 0, width: 1000, height: 562 }) as DOMRect;
    // The left edge is 45 degrees left of 50: past north, at 925.
    stage.dispatchEvent(new MouseEvent('click', { clientX: 0, clientY: 281, bubbles: true }));
    await settle(fixture);
    builder.answerBeat.mockResolvedValue(answered('preop-b4', 'hunt'));
    button(el, 'Check my answer').click();
    await settle(fixture);
    expect(builder.answerBeat.mock.calls[0][1]).toEqual({
      beatId: 'preop-b4',
      taps: [{ x: 925, y: 500 }],
    });

    // Dragging 300 px right turns the view 75 left: from 50 round to 975.
    const before = el.querySelector('.horizon') !== null;
    stage.dispatchEvent(new MouseEvent('pointerdown', { clientX: 500, bubbles: true }));
    stage.dispatchEvent(new MouseEvent('pointermove', { clientX: 800, bubbles: true }));
    stage.dispatchEvent(new MouseEvent('pointerup', { bubbles: true }));
    await settle(fixture);
    expect(before).toBe(true);
    expect((fixture.componentInstance as unknown as { yaw(): number }).yaw()).toBeCloseTo(975, 5);
  });
});
