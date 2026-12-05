import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { gradeActivity, percent, type ActivityResponses } from './activity-grade';
import type { CardGameConfig } from './card-game.model';

/**
 * The same cases the Rust grader runs (rust/forge-deck/tests/activity.rs). The server
 * grades with Rust; the editor's preview with this copy. These cases keep them identical.
 */
interface Case {
  name: string;
  config: string;
  responses: ActivityResponses;
  error?: boolean;
  expect?: {
    score: number | null;
    correctCount: number;
    totalItems: number;
    passed: boolean;
    unsafe: boolean;
    wrong: string[];
  };
}

const fixtures = JSON.parse(
  readFileSync(
    join(__dirname, '../../../../rust/forge-deck/tests/fixtures/activity-grading.json'),
    'utf8',
  ),
) as { configs: Record<string, CardGameConfig>; cases: Case[] };

describe('gradeActivity (shared cases with the Rust grader)', () => {
  it('has the shared cases', () => {
    expect(fixtures.cases.length).toBeGreaterThanOrEqual(20);
  });

  it.each(fixtures.cases.map((c) => [c.name, c] as const))('%s', (_name, c) => {
    const grade = gradeActivity(fixtures.configs[c.config], c.responses);
    if (c.error) {
      expect(grade).toBeNull();
      return;
    }
    if (!grade || !c.expect) throw new Error(`${c.name}: expected a grade`);
    const want = c.expect;
    expect(grade.score).toBe(want.score);
    expect(grade.correctCount).toBe(want.correctCount);
    expect(grade.totalItems).toBe(want.totalItems);
    expect(grade.passed).toBe(want.passed);
    expect(grade.unsafe).toBe(want.unsafe);
    expect(grade.items.filter((i) => !i.correct).map((i) => i.id)).toEqual(want.wrong);
  });
});

describe('percent', () => {
  it('rounds like Math.round, as the Rust grader does', () => {
    expect(percent(2, 3)).toBe(67);
    expect(percent(1, 8)).toBe(13);
    expect(percent(23, 40)).toBe(57);
    expect(percent(0, 0)).toBe(0);
  });
});

describe('gradeActivity pass marks', () => {
  it('refuses a config whose pass mark is not a whole percentage', () => {
    const sort = fixtures.configs['sort'];
    const responses = { placements: { c1: 'tag', c2: 'ok', c3: 'tag' } };
    for (const bad of [101, -1, 79.5, '80']) {
      expect(gradeActivity({ ...sort, passMark: bad } as CardGameConfig, responses)).toBeNull();
    }
  });
});
