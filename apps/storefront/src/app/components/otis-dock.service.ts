import { Injectable, signal } from '@angular/core';

/** Lets any part of the site open the Otis chat (e.g. an "Ask Otis" button). */
@Injectable({ providedIn: 'root' })
export class OtisDock {
  readonly isOpen = signal(false);
  /** Bumped when someone asks Otis to say his welcome out loud. */
  readonly welcomeRequests = signal(0);

  open(): void {
    this.isOpen.set(true);
  }

  close(): void {
    this.isOpen.set(false);
  }

  /** Open the chat and play the spoken welcome (call from a click). */
  welcome(): void {
    this.isOpen.set(true);
    this.welcomeRequests.update((n) => n + 1);
  }
}
