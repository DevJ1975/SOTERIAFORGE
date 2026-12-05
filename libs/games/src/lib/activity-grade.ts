import type {
  CardGameConfig,
  InspectHotspotsConfig,
  ScenarioCardsConfig,
  SortBucketsConfig,
} from './card-game.model';

/**
 * What the learner did in an activity. The browser sends this, never a score: the server
 * grades it with `forge_deck` (rust/forge-deck/src/activity.rs). Each kind uses its own
 * field and leaves the others out.
 */
export interface ActivityResponses {
  /** sort_buckets: card id -> bucket id, for every card. */
  placements?: Record<string, string>;
  /** inspect_hotspots: spot id -> verdict, for every spot. */
  verdicts?: Record<string, 'ok' | 'defect'>;
  /** inspect_hotspots: tag it out, or put it to work. */
  decision?: 'remove' | 'proceed';
  /** scenario_cards: scenario id -> choice id, for every scenario. */
  choices?: Record<string, string>;
  /** match_pairs: pairs of cards turned over. */
  attempts?: number;
  /** flip_reveal: the cards turned over (all of them). */
  revealed?: string[];
}

/** One gradable item: a card, a spot, a scenario, or an inspection's `decision`. */
export interface ActivityItemMark {
  id: string;
  correct: boolean;
  /**
   * The right answer(s): bucket ids, 'ok' / 'defect', choice ids, or 'remove' /
   * 'proceed'. The server sends them only once the lesson is complete; empty until then.
   */
  expected: string[];
  /** The author's feedback on the learner's choice (scenario_cards). */
  feedback?: string;
}

/** The grade of a finished run. Same shape from the server and from {@link gradeActivity}. */
export interface ActivityGrade {
  kind: CardGameConfig['kind'];
  totalItems: number;
  correctCount: number;
  /** 0-100; null for flip_reveal, which is completion only. */
  score: number | null;
  /** The activity's pass mark, when its author set one. */
  passMark: number | null;
  /** Whether the run completes the lesson: always, unless a pass mark isn't reached. */
  passed: boolean;
  /** inspect_hotspots: equipment with a defect was put to work (scores 0). */
  unsafe: boolean;
  items: ActivityItemMark[];
}

/** Grades a finished run. The learner app passes one that asks the server. */
export type ActivityGrader = (responses: ActivityResponses) => Promise<ActivityGrade>;

/**
 * `Math.round(correct / total * 100)`, as the Rust grader computes it (`percent`).
 */
export function percent(correct: number, total: number): number {
  if (total === 0) return 0;
  return Math.min(100, Math.max(0, Math.round((correct / total) * 100)));
}

class RunError extends Error {}

function sameKeys(answers: Record<string, unknown> | undefined, ids: string[]): boolean {
  const given = Object.keys(answers ?? {});
  return given.length === ids.length && ids.every((id) => Object.hasOwn(answers ?? {}, id));
}

function only(r: ActivityResponses, allowed: (keyof ActivityResponses)[]): void {
  const used: [keyof ActivityResponses, boolean][] = [
    ['placements', Object.keys(r.placements ?? {}).length > 0],
    ['verdicts', Object.keys(r.verdicts ?? {}).length > 0],
    ['decision', r.decision !== undefined],
    ['choices', Object.keys(r.choices ?? {}).length > 0],
    ['attempts', r.attempts !== undefined],
    ['revealed', (r.revealed ?? []).length > 0],
  ];
  const known = new Set(used.map(([k]) => k as string));
  if (Object.keys(r).some((k) => !known.has(k))) throw new RunError('unknown field');
  if (used.some(([name, set]) => set && !allowed.includes(name))) {
    throw new RunError('answers for a different kind of activity');
  }
}

function sortItems(cfg: SortBucketsConfig, r: ActivityResponses): ActivityItemMark[] {
  const placements = r.placements ?? {};
  if (
    !sameKeys(
      placements,
      cfg.cards.map((c) => c.id),
    )
  )
    throw new RunError('every card');
  const bucketIds = new Set(cfg.buckets.map((b) => b.id));
  return cfg.cards.map((card) => {
    const placed = placements[card.id];
    if (!bucketIds.has(placed)) throw new RunError('unknown bucket');
    const expected = cfg.buckets
      .filter((b) => (b.correctCardIds ?? []).includes(card.id))
      .map((b) => b.id);
    return { id: card.id, correct: expected.includes(placed), expected };
  });
}

function inspectItems(
  cfg: InspectHotspotsConfig,
  r: ActivityResponses,
): { items: ActivityItemMark[]; unsafe: boolean } {
  const verdicts = r.verdicts ?? {};
  if (
    !sameKeys(
      verdicts,
      cfg.spots.map((s) => s.id),
    )
  )
    throw new RunError('every spot');
  const items: ActivityItemMark[] = cfg.spots.map((spot) => {
    const v = verdicts[spot.id];
    if (v !== 'ok' && v !== 'defect') throw new RunError('verdict');
    const defect = spot.defect === true;
    return {
      id: spot.id,
      correct: (v === 'defect') === defect,
      expected: [defect ? 'defect' : 'ok'],
    };
  });
  if (r.decision !== 'remove' && r.decision !== 'proceed') throw new RunError('decision');
  const hasDefect = cfg.spots.some((s) => s.defect === true);
  const remove = r.decision === 'remove';
  items.push({
    id: 'decision',
    correct: remove === hasDefect,
    expected: [hasDefect ? 'remove' : 'proceed'],
  });
  return { items, unsafe: !remove && hasDefect };
}

function scenarioItems(cfg: ScenarioCardsConfig, r: ActivityResponses): ActivityItemMark[] {
  const choices = r.choices ?? {};
  if (
    !sameKeys(
      choices,
      cfg.scenarios.map((s) => s.id),
    )
  )
    throw new RunError('every scenario');
  return cfg.scenarios.map((s) => {
    const choice = s.choices.find((c) => c.id === choices[s.id]);
    if (!choice) throw new RunError('unknown choice');
    const mark: ActivityItemMark = {
      id: s.id,
      correct: choice.isCorrect === true,
      expected: s.choices.filter((c) => c.isCorrect === true).map((c) => c.id),
    };
    if (choice.feedback !== undefined) mark.feedback = choice.feedback;
    return mark;
  });
}

/**
 * Grades a finished run in the browser, for the editor's preview. A copy of the Rust
 * grader the server uses: both run the cases in
 * `rust/forge-deck/tests/fixtures/activity-grading.json`, so they can't drift apart.
 * Returns null when the responses aren't a finished run (the server answers 400).
 */
export function gradeActivity(
  config: CardGameConfig,
  responses: ActivityResponses,
): ActivityGrade | null {
  const raw = (config as { passMark?: unknown }).passMark;
  if (
    raw !== undefined &&
    raw !== null &&
    !(typeof raw === 'number' && Number.isInteger(raw) && raw >= 0 && raw <= 100)
  ) {
    return null;
  }
  const passMark = typeof raw === 'number' ? raw : null;
  try {
    let items: ActivityItemMark[] = [];
    let total = 0;
    let correct = 0;
    let score: number | null = null;
    let unsafe = false;
    switch (config.kind) {
      case 'flip_reveal': {
        only(responses, ['revealed']);
        const ids = config.cards.map((c) => c.id);
        const seen = new Set(responses.revealed ?? []);
        if (seen.size !== (responses.revealed ?? []).length || seen.size !== ids.length) {
          throw new RunError('every card');
        }
        if (!ids.every((id) => seen.has(id))) throw new RunError('every card');
        total = correct = ids.length;
        break;
      }
      case 'match_pairs': {
        only(responses, ['attempts']);
        const n = config.pairs.length;
        const attempts = responses.attempts ?? 0;
        if (!Number.isInteger(attempts) || n === 0 || attempts < n || attempts > 10_000) {
          throw new RunError('attempts');
        }
        total = correct = n;
        score = percent(n, attempts);
        break;
      }
      case 'sort_buckets':
        only(responses, ['placements']);
        items = sortItems(config, responses);
        break;
      case 'scenario_cards':
        only(responses, ['choices']);
        items = scenarioItems(config, responses);
        break;
      case 'inspect_hotspots': {
        only(responses, ['verdicts', 'decision']);
        ({ items, unsafe } = inspectItems(config, responses));
        break;
      }
      default:
        return null;
    }
    if (items.length > 0) {
      total = items.length;
      correct = items.filter((i) => i.correct).length;
      score = unsafe ? 0 : percent(correct, total);
    }
    if (total === 0) return null;
    const passed = score === null || passMark === null || score >= passMark;
    return {
      kind: config.kind,
      totalItems: total,
      correctCount: correct,
      score,
      passMark,
      passed,
      unsafe,
      items,
    };
  } catch (e) {
    if (e instanceof RunError) return null;
    throw e;
  }
}

/** The local grader as an {@link ActivityGrader}, for hosts with no server (previews). */
export function localGrader(config: CardGameConfig): ActivityGrader {
  return async (responses) => {
    const grade = gradeActivity(config, responses);
    if (!grade) throw new Error('That is not a finished run of this activity.');
    return grade;
  };
}
