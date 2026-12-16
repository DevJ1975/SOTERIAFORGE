import type { ApiOfflineLesson, OfflineReason } from '@assurance/lms-core';

/** Plain words for why part of a lesson needs a connection. */
export const OFFLINE_REASON_LABELS: Record<OfflineReason, string> = {
  vimeo: 'Vimeo video',
  youtube: 'YouTube video',
  link: 'video from another website',
  package: 'SCORM package',
  simulation: 'simulator',
  quiz: 'quiz',
  game: 'game',
  not_published: 'slides not published yet',
};

/** "Needs connection: Vimeo video" style tag text for a lesson, or null when it plays offline. */
export function offlineLessonTag(lesson: ApiOfflineLesson | undefined): string | null {
  if (!lesson || lesson.availability === 'full') return null;
  const why = lesson.reasons.map((r) => OFFLINE_REASON_LABELS[r]).join(', ');
  return lesson.availability === 'none'
    ? `Needs connection${why ? `: ${why}` : ''}`
    : `Some slides need connection${why ? `: ${why}` : ''}`;
}

/** Compact size, e.g. "48 MB". */
export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 MB';
  const mb = bytes / 1024 ** 2;
  if (mb < 1) return '<1 MB';
  if (mb < 1024) return `${mb < 10 ? mb.toFixed(1) : Math.round(mb)} MB`;
  return `${(mb / 1024).toFixed(1)} GB`;
}
