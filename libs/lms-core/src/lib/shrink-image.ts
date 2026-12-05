/**
 * Pictures are shrunk in the author's browser before upload, so no large files reach
 * the server (Jay's rule): at most 1920 px wide, aiming for ~300 KB, never over 2 MB.
 */

export const MAX_PICTURE_WIDTH = 1920;
export const TARGET_PICTURE_BYTES = 300 * 1024;
export const MAX_PICTURE_BYTES = 2 * 1024 * 1024;
export const PICTURE_TYPES = ['image/jpeg', 'image/png', 'image/webp', 'image/gif'];

export class PictureTooLarge extends Error {
  constructor() {
    super('This picture is still over 2 MB after shrinking. Try a smaller one.');
  }
}

export class NotAPicture extends Error {
  constructor() {
    super('Choose a JPEG, PNG, WebP or GIF picture.');
  }
}

/** The size to draw at: the original if it fits, else scaled down to `maxWidth`. */
export function fitWidth(width: number, height: number, maxWidth = MAX_PICTURE_WIDTH) {
  if (width <= maxWidth) return { width, height };
  return { width: maxWidth, height: Math.round((height * maxWidth) / width) };
}

/** A smaller JPEG (or WebP where supported) of `file`, with its new file name. */
export async function shrinkPicture(file: File): Promise<{ blob: Blob; fileName: string }> {
  if (!PICTURE_TYPES.includes(file.type)) throw new NotAPicture();
  const bitmap = await createImageBitmap(file);
  const { width, height } = fitWidth(bitmap.width, bitmap.height);
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('This browser cannot resize pictures.');
  ctx.fillStyle = '#ffffff'; // transparent PNGs become white, not black, as JPEG
  ctx.fillRect(0, 0, width, height);
  ctx.drawImage(bitmap, 0, 0, width, height);
  bitmap.close();

  let blob: Blob | null = null;
  for (const quality of [0.85, 0.75, 0.65, 0.5]) {
    blob = await new Promise<Blob | null>((resolve) =>
      canvas.toBlob(resolve, 'image/jpeg', quality),
    );
    if (blob && blob.size <= TARGET_PICTURE_BYTES) break;
  }
  if (!blob || blob.size > MAX_PICTURE_BYTES) throw new PictureTooLarge();
  const base = file.name.replace(/\.[^.]+$/, '') || 'picture';
  return { blob, fileName: `${base}.jpg` };
}
