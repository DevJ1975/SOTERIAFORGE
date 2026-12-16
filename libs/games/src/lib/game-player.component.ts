import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';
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
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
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
            <assurance-document-hunt
              [config]="scenarios()"
              (completed)="completed.emit($event)"
            />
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
  readonly completed = output<GameResult>();

  protected readonly hotspots = computed(() => this.config() as InspectHotspotsConfig);
  protected readonly scenarios = computed(() => this.config() as ScenarioCardsConfig);
  protected readonly scenarioMode = computed(() => this.scenarios().mode ?? 'cards');
  protected readonly sort = computed(() => this.config() as SortBucketsConfig);
}
