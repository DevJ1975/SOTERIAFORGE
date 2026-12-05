import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { ASSURANCE_ENV, forgeApiUrl } from '@assurance/auth';
import { firstValueFrom } from 'rxjs';

/**
 * The course builder's slide decks (`slides` lessons). The JSON shape is defined by the
 * Rust crate `rust/forge-deck`; the server stores only what that crate accepts.
 */

export type Layout = 'title' | 'content' | 'media_left' | 'media_right' | 'full_media' | 'activity';
export type Tone = 'hazard' | 'tip' | 'rule';
export type Transition = 'none' | 'fade' | 'slide' | 'zoom' | 'wipe';

export type Background =
  | { kind: 'color'; color: string }
  | { kind: 'picture'; assetRef: string; dim?: boolean };

export interface Narration {
  script: string;
  voice: string;
}

export type Block =
  | { type: 'text'; id: string; text: string }
  | { type: 'bullets'; id: string; items: string[] }
  | { type: 'picture'; id: string; assetRef: string; alt: string }
  | { type: 'video'; id: string; url: string; mustFinish?: boolean }
  | { type: 'callout'; id: string; tone: Tone; text: string }
  | { type: 'check'; id: string; questionId: string }
  | { type: 'game'; id: string; gameId: string }
  | { type: 'acknowledge'; id: string; text: string }
  | QuestionBlock;

export interface Choice {
  id: string;
  text: string;
}

/**
 * A question written on the slide. Learners' copy of the deck has no `correct` or
 * `explain`: the server grades each answer (`BuilderApi.answer`).
 */
export interface QuestionBlock {
  type: 'question';
  id: string;
  prompt: string;
  choices: Choice[];
  /** Ids of the right choices. Authors only. */
  correct?: string[];
  /** "Choose all that apply". */
  multiple?: boolean;
  /** Shown after the learner answers. */
  explain?: string;
  /** Earned when the first answer is right. */
  xp: number;
}

export type BlockType = Block['type'];

export interface Slide {
  id: string;
  title: string;
  layout?: Layout;
  blocks: Block[];
  notes?: string;
  narration?: Narration;
  hidden?: boolean;
  transition?: Transition;
  background?: Background;
}

export interface Deck {
  format: number;
  slides: Slide[];
}

export interface DeckIssue {
  severity: 'blocker' | 'warning';
  code: string;
  message: string;
  slideId: string | null;
  blockId: string | null;
  words?: string[];
}

export interface DeckStats {
  slides: number;
  visibleSlides: number;
  words: number;
  narrationChars: number;
  narratedSlides: number;
  questions: number;
  videos: number;
  pictures: number;
  estimatedMinutes: number;
}

export interface DeckDraft {
  lessonId: string;
  deck: Deck;
  /** 0 until the first save. Every save names the revision it was based on. */
  revision: number;
  publishedVersion: number | null;
  issues: DeckIssue[];
  stats: DeckStats;
}

export interface DeckVersion {
  number: number;
  sha256: string;
  publishedAt: string;
  publishedBy: string | null;
}

export interface PublishedDeck {
  lessonId: string;
  version: number;
  deck: Deck;
  /** Recorded narration by slide id: an `asset:<uuid>` audio ref. */
  narration?: Record<string, string>;
  /** Uploaded video clip by slide id (`asset:<uuid>`), shown in place of the slide's picture. */
  clips?: Record<string, string>;
}

/** Uploaded video clips by slide id, each an `asset:<uuid>` ref. */
export interface SlideClips {
  clips: Record<string, string>;
}

export interface XpAward {
  awarded: number;
  totalXp: number;
  level: number;
  leveledUp: boolean;
  streakDays: number;
  streakExtended: boolean;
}

/** A learner's state on one question. */
export interface SlideAnswer {
  blockId: string;
  firstCorrect: boolean;
  solved: boolean;
  attempts: number;
  xpAwarded: number;
  /** Empty until the question is solved. */
  correctChoiceIds: string[];
  explain: string;
  /** On an answer just given: whether it was right. */
  correct?: boolean;
  /** On a right first answer: the XP it earned. */
  award?: XpAward | null;
}

export interface NarrationVoice {
  id: string;
  name: string;
  gender: 'female' | 'male';
  language: string;
  lang: string;
  style: string;
}

@Injectable({ providedIn: 'root' })
export class BuilderApi {
  private readonly http = inject(HttpClient);
  private readonly base = inject(ASSURANCE_ENV).apiBaseUrl;

  private url(path: string): string {
    if (!this.base) throw new Error('The Forge API is not configured.');
    return forgeApiUrl(this.base, `/api/builder/${path}`);
  }

  draft(lessonId: string): Promise<DeckDraft> {
    return firstValueFrom(this.http.get<DeckDraft>(this.url(`lessons/${lessonId}/deck`)));
  }

  /** 409 when someone else saved since `revision`. */
  saveDraft(lessonId: string, deck: Deck, revision: number): Promise<DeckDraft> {
    return firstValueFrom(
      this.http.put<DeckDraft>(this.url(`lessons/${lessonId}/deck`), { deck, revision }),
    );
  }

  /** 400 with `{issues}` while the checklist has blockers. */
  publish(lessonId: string, revision: number): Promise<DeckVersion> {
    return firstValueFrom(
      this.http.post<DeckVersion>(this.url(`lessons/${lessonId}/publish`), { revision }),
    );
  }

  versions(lessonId: string): Promise<DeckVersion[]> {
    return firstValueFrom(this.http.get<DeckVersion[]>(this.url(`lessons/${lessonId}/versions`)));
  }

  /** What learners play. 404 until the deck is first published. */
  published(lessonId: string): Promise<PublishedDeck> {
    return firstValueFrom(this.http.get<PublishedDeck>(this.url(`lessons/${lessonId}/published`)));
  }

  /** The learner's answers so far to this lesson's slide questions. */
  answers(lessonId: string): Promise<SlideAnswer[]> {
    return firstValueFrom(this.http.get<SlideAnswer[]>(this.url(`lessons/${lessonId}/answers`)));
  }

  /** Answer a question on the published deck. The server grades it and pays the XP. */
  answer(lessonId: string, blockId: string, choiceIds: string[]): Promise<SlideAnswer> {
    return firstValueFrom(
      this.http.post<SlideAnswer>(this.url(`lessons/${lessonId}/answers`), { blockId, choiceIds }),
    );
  }

  /** Uploaded video clips on a lesson's slides (staff). */
  clips(lessonId: string): Promise<SlideClips> {
    return firstValueFrom(this.http.get<SlideClips>(this.url(`lessons/${lessonId}/clips`)));
  }

  /** Put a video uploaded through the assets API on a slide. Not versioned: live at once. */
  setClip(lessonId: string, slideId: string, assetRef: string): Promise<SlideClips> {
    return firstValueFrom(
      this.http.put<SlideClips>(this.url(`lessons/${lessonId}/clips/${slideId}`), { assetRef }),
    );
  }

  removeClip(lessonId: string, slideId: string): Promise<SlideClips> {
    return firstValueFrom(
      this.http.delete<SlideClips>(this.url(`lessons/${lessonId}/clips/${slideId}`)),
    );
  }

  voices(): Promise<NarrationVoice[]> {
    return firstValueFrom(this.http.get<NarrationVoice[]>(this.url('voices')));
  }
}
