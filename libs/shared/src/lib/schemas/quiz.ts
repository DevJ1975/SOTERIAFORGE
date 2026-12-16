import { z } from 'zod';
import { GAME_ENGINES, QUESTION_TYPES } from '../constants';
import { auditable, count, docId, storageRef, tenantId } from './primitives';

/**
 * Where a quiz picture or read-aloud clip lives: an uploaded file (`asset:<uuid>`, which
 * the apps turn into a short-lived link) or an https address. Nothing else, so a quiz
 * can't point a learner's device at a `javascript:` or plain-http URL.
 */
export const quizMediaRef = z
  .string()
  .max(2000)
  .regex(/^(asset:[0-9a-f-]{36}|https:\/\/\S+)$/i, 'Use an uploaded file or an https link.');

/**
 * A picture on a question, an answer or a matching item. `alt` is required: it is what a
 * screen reader says, and what the read-aloud button says for a picture-only answer.
 */
export const quizImage = z.object({
  src: quizMediaRef,
  alt: z.string().min(1).max(300),
});
export type QuizImage = z.infer<typeof quizImage>;

const baseQuestion = z.object({
  id: docId,
  type: z.enum(QUESTION_TYPES),
  prompt: z.string().min(1),
  points: count.default(1),
  /**
   * Many Forge learners read little or not at all, so a question can carry a photo of
   * the thing it asks about ("Which glove goes with this drum?").
   */
  image: quizImage.optional(),
  /**
   * A recorded Coach Ray clip reading the question and its answers. The read-aloud
   * button plays it when present and falls back to the device's own voice otherwise.
   */
  audio: quizMediaRef.optional(),
});

/** Discriminated-ish question variants kept flexible for the builder. */
export const quizQuestion = baseQuestion.extend({
  /** Options for choice/ordering/matching questions. */
  options: z
    .array(
      z.object({
        id: docId,
        /** May be blank when the option is a picture: then the picture's `alt` names it. */
        text: z.string(),
        isCorrect: z.boolean().optional(),
        /** Picture answer: learners tap the photo instead of reading a sentence. */
        image: quizImage.optional(),
      }),
    )
    .default([]),
  /**
   * Matching only: pictures for the items, keyed by the item's text exactly as it
   * appears in `answerKey` ("left:right"). A left item with a picture becomes a photo
   * the learner drags (or taps) the right label onto.
   */
  matchingImages: z.record(z.string(), quizImage).optional(),
  /** Correct answers for fill-in / ordering keyed by option id or text. */
  answerKey: z.array(z.string()).default([]),
  feedback: z
    .object({ correct: z.string().optional(), incorrect: z.string().optional() })
    .optional(),
  /** Must-know: a wrong answer fails the attempt whatever the score. */
  critical: z.boolean().optional(),
  /** The course objective it tests; a drawn quiz spreads its questions across them. */
  objective: z.string().max(100).optional(),
});
export type QuizQuestion = z.infer<typeof quizQuestion>;

/** /tenants/{tenantId}/quizzes/{quizId} */
export const quiz = auditable.extend({
  id: docId,
  tenantId,
  title: z.string().min(1).max(300),
  questions: z.array(quizQuestion).default([]),
  passThreshold: z.number().min(0).max(100).default(70),
  maxAttempts: count.optional(),
  /** Ask each attempt this many questions drawn from the bank (critical ones always). */
  drawCount: count.optional(),
  randomize: z.boolean().default(false),
  scoring: z.enum(['percent', 'points']).default('percent'),
});
export type Quiz = z.infer<typeof quiz>;

/** /tenants/{tenantId}/games/{gameId} — interactive card/mini games. */
export const game = auditable.extend({
  id: docId,
  tenantId,
  title: z.string().min(1).max(300),
  engine: z.enum(GAME_ENGINES),
  /** Template-driven, no-code config consumed by the Phaser/PixiJS renderer. */
  config: z.record(z.string(), z.unknown()).default({}),
  assetRefs: z.array(storageRef).default([]),
  /** Optional Rive character bound to reactive states. */
  riveAssetRef: storageRef.optional(),
});
export type Game = z.infer<typeof game>;
