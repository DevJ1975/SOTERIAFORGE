import { AVATAR_PRESETS, avatarSrc } from './avatars';

describe('avatarSrc', () => {
  it('shows initials when nothing is chosen', () => {
    expect(avatarSrc('', null)).toBeNull();
    expect(avatarSrc(undefined, undefined)).toBeNull();
  });

  it('maps a preset to its artwork', () => {
    expect(avatarSrc('preset:welder', null)).toBe('assets/avatars/welder.svg');
  });

  it('maps a preset to its animated artwork when asked', () => {
    expect(avatarSrc('preset:welder', null, undefined, { live: true })).toBe(
      'assets/avatars/live/welder.svg',
    );
    expect(avatarSrc('photo', 'https://x/p.jpg', undefined, { live: true })).toBe(
      'https://x/p.jpg',
    );
  });

  it('ignores an unknown preset rather than building a path from it', () => {
    expect(avatarSrc('preset:../../evil', null)).toBeNull();
  });

  it('uses the signed photo URL for a photo', () => {
    expect(avatarSrc('photo', 'https://x/p.jpg')).toBe('https://x/p.jpg');
    expect(avatarSrc('photo', null)).toBeNull();
  });

  it('has unique slugs and both people and icons', () => {
    const slugs = AVATAR_PRESETS.map((p) => p.slug);
    expect(new Set(slugs).size).toBe(slugs.length);
    expect(AVATAR_PRESETS.some((p) => p.kind === 'person')).toBe(true);
    expect(AVATAR_PRESETS.some((p) => p.kind === 'icon')).toBe(true);
  });
});
