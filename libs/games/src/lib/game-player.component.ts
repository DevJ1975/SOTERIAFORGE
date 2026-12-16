import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';
import { ReadAloudButtonComponent } from '@assurance/sfx';
import type { ActivityGrader } from './activity-grade';
import { AccessibleCardGameComponent } from './accessible-card-game.component';
import {
  type CardGameConfig,
  type GameResult,
  type InspectHotspotsConfig,
  type ScenarioCardsConfig,
  type SortBucketsConfig,
} from './card-game.model';
import { DocumentHuntComponent } from './document-hunt.component';
import { HotspotInspectionComponent } from './hotspot-inspection.component';
import { SortBoardComponent } from './sort-board.component';
import { StoryCardsComponent } from './story-cards.component';

/**
 * Plays any card-game config with the renderer that suits its kind: the
 * point-and-click inspection, the drag-and-drop sort board, a scenario story told
 * beat by beat or a document to search (SDS Explorer), or the accessible card game
 * for the rest. Every renderer works with a keyboard and a screen reader.
 */
@Component({
  selector: 'assurance-game-player',
  standalone: true,
  imports: [
    AccessibleCardGameComponent,
    DocumentHuntComponent,
    HotspotInspectionComponent,
    SortBoardComponent,
    StoryCardsComponent,
    ReadAloudButtonComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  styles: [
    `
      .gp__listen {
        display: flex;
        justify-content: flex-end;
        margin-bottom: 0.5rem;
      }
    `,
  ],
  template: `
    <!-- Listen: Coach Ray's recorded intro when the game has one, the device's voice
         reading the title, instructions and every card and box otherwise. For learners
         who read little; the game itself is played with pictures. -->
    <div class="gp__listen">
      <assurance-read-aloud [text]="speech()" [clipUrl]="clipUrl()" what="the instructions" />
    </div>
    @switch (config().kind) {
      @case ('inspect_hotspots') {
        <assurance-hotspot-inspection
          [config]="hotspots()"
          [imageUrl]="imageUrl()"
          [grader]="grader()"
          (completed)="completed.emit($event)"
        />
      }
      @case ('sort_buckets') {
        <assurance-sort-board
          [config]="sort()"
          [grader]="grader()"
          [cardImages]="cardImages()"
          (completed)="completed.emit($event)"
        />
      }
      @case ('scenario_cards') {
        @switch (scenarioMode()) {
          @case ('story') {
            <assurance-story-cards
              [config]="scenarios()"
              [images]="cardImages()"
              (completed)="completed.emit($event)"
            />
          }
          @case ('document') {
            <assurance-document-hunt [config]="scenarios()" (completed)="completed.emit($event)" />
          }
          @default {
            <assurance-accessible-card-game
              [config]="config()"
              (completed)="completed.emit($event)"
            />
          }
        }
      }
      @default {
        <assurance-accessible-card-game
          [config]="config()"
          [images]="cardImages()"
          (completed)="completed.emit($event)"
        />
      }
    }
  `,
})
export class GamePlayerComponent {
  readonly config = input.required<CardGameConfig>();
  /** The resolved picture URL when an `inspect_hotspots` config points at an `asset:` ref. */
  readonly imageUrl = input<string | null>(null);
  /**
   * Resolved picture URLs, by the id of what they belong to: a sort board's card, a
   * match game's face, a story's beat.
   */
  readonly cardImages = input<Readonly<Record<string, string>>>({});
  /**
   * Grades sort boards and inspections, which learners play without the answer key.
   * The learner app passes one that asks the server; without one they grade locally.
   */
  readonly grader = input<ActivityGrader | null>(null);
  /** The game's recorded read-aloud clip (`audioUrl`), resolved by the host. */
  readonly clipUrl = input<string | null>(null);
  readonly completed = output<GameResult>();

  protected readonly hotspots = computed(() => this.config() as InspectHotspotsConfig);
  protected readonly scenarios = computed(() => this.config() as ScenarioCardsConfig);
  protected readonly scenarioMode = computed(() => this.scenarios().mode ?? 'cards');
  protected readonly sort = computed(() => this.config() as SortBucketsConfig);
  protected readonly speech = computed(() => gameSpeech(this.config()));
}

/**
 * What the Listen button reads for a game when it has no recorded clip: its title, how
 * to play, and the names of everything on screen, so a learner who can't read the cards
 * hears them. Kept to the words of the game itself; nothing that gives away answers.
 */
export function gameSpeech(config: CardGameConfig): string {
  // A full stop after the title gives the voice a pause before the instructions.
  const parts: string[] = [/[.!?]$/.test(config.title.trim()) ? config.title : `${config.title}.`];
  switch (config.kind) {
    case 'sort_buckets':
      parts.push('Drag each card into the box where it belongs.');
      parts.push(`The boxes are: ${config.buckets.map((b) => b.label).join(', ')}.`);
      parts.push(`The cards are: ${config.cards.map((c) => c.label).join(', ')}.`);
      break;
    case 'match_pairs':
      parts.push('Turn over two cards at a time and find the pairs that go together.');
      break;
    case 'flip_reveal':
      parts.push('Tap each card to turn it over.');
      break;
    case 'inspect_hotspots':
      parts.push(
        'Look at every marked spot on the picture. Say if each one is OK or a defect, then decide.',
      );
      break;
    case 'scenario_cards':
      parts.push('For each situation, pick the best thing to do.');
      if ((config.mode ?? 'cards') === 'cards') {
        for (const s of config.scenarios) {
          parts.push(s.prompt);
          parts.push(s.choices.map((c) => c.text).join('. '));
        }
      }
      break;
  }
  return parts.filter((p) => p.trim()).join(' ');
}
