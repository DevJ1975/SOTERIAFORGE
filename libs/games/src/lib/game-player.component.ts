import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';
import type { ActivityGrader } from './activity-grade';
import { AccessibleCardGameComponent } from './accessible-card-game.component';
import {
  type CardGameConfig,
  type GameResult,
  type InspectHotspotsConfig,
  type SortBucketsConfig,
} from './card-game.model';
import { HotspotInspectionComponent } from './hotspot-inspection.component';
import { SortBoardComponent } from './sort-board.component';

/**
 * Plays any card-game config with the renderer that suits its kind: the
 * point-and-click inspection, the drag-and-drop sort board, or the accessible
 * card game for the rest. Every renderer works with a keyboard and a screen reader.
 */
@Component({
  selector: 'assurance-game-player',
  standalone: true,
  imports: [AccessibleCardGameComponent, HotspotInspectionComponent, SortBoardComponent],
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
      @default {
        <assurance-accessible-card-game [config]="config()" (completed)="completed.emit($event)" />
      }
    }
  `,
})
export class GamePlayerComponent {
  readonly config = input.required<CardGameConfig>();
  /** The resolved picture URL when an `inspect_hotspots` config points at an `asset:` ref. */
  readonly imageUrl = input<string | null>(null);
  /** Resolved picture URLs of a sort board's picture cards, by card id. */
  readonly cardImages = input<Readonly<Record<string, string>>>({});
  /**
   * Grades sort boards and inspections, which learners play without the answer key.
   * The learner app passes one that asks the server; without one they grade locally.
   */
  readonly grader = input<ActivityGrader | null>(null);
  readonly completed = output<GameResult>();

  protected readonly hotspots = computed(() => this.config() as InspectHotspotsConfig);
  protected readonly sort = computed(() => this.config() as SortBucketsConfig);
}
