import { ChangeDetectionStrategy, Component } from '@angular/core';
import { AnnouncementsComponent } from '@assurance/lms-core';

/** News from Soteria Forge to every member of every organization (push + app Updates). */
@Component({
  selector: 'assurance-superadmin-announcements-page',
  standalone: true,
  imports: [AnnouncementsComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<assurance-announcements [platform]="true" />`,
})
export class AnnouncementsPageComponent {}
