import { ChangeDetectionStrategy, Component } from '@angular/core';
import { AnnouncementsComponent } from '@assurance/lms-core';

/** News for this organization's members: a push to the app and a card under Updates. */
@Component({
  selector: 'assurance-admin-announcements-page',
  standalone: true,
  imports: [AnnouncementsComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<assurance-announcements />`,
})
export class AnnouncementsPageComponent {}
