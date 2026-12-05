import { fitWidth, squareCrop } from './shrink-image';

describe('picture sizing', () => {
  it('crops the centred square of a landscape or portrait photo', () => {
    expect(squareCrop(1200, 800)).toEqual({ sx: 200, sy: 0, side: 800 });
    expect(squareCrop(600, 900)).toEqual({ sx: 0, sy: 150, side: 600 });
    expect(squareCrop(512, 512)).toEqual({ sx: 0, sy: 0, side: 512 });
  });

  it('only scales pictures down', () => {
    expect(fitWidth(800, 600)).toEqual({ width: 800, height: 600 });
    expect(fitWidth(3840, 2160)).toEqual({ width: 1920, height: 1080 });
  });
});
