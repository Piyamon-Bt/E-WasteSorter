/**
 * Public demo build (the Vercel deployment), set with VITE_DEMO=true at build time.
 * The backend is then on the same site and always in mock mode; see api/index.py.
 */
export const DEMO = import.meta.env.VITE_DEMO === 'true'

// Vercel functions accept at most ~4.5 MB per request, and the analysis sends six photos at once,
// so the demo shrinks photos in the browser first. 1600 px is still far above what the checks need.
const DEMO_MAX_SIDE = 1600
const DEMO_KEEP_BYTES = 600 * 1024

/** A smaller JPEG copy of a decodable photo; the original when it is already small. */
export async function shrinkPhoto(file: File, url: string, width: number, height: number): Promise<File> {
  const scale = Math.min(1, DEMO_MAX_SIDE / Math.max(width, height))
  if (scale === 1 && file.size <= DEMO_KEEP_BYTES) return file
  const img = new Image()
  img.src = url
  await img.decode()
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(width * scale)
  canvas.height = Math.round(height * scale)
  canvas.getContext('2d')?.drawImage(img, 0, 0, canvas.width, canvas.height)
  const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.85))
  if (!blob || blob.size >= file.size) return file
  return new File([blob], file.name.replace(/\.[^.]+$/, '') + '.jpg', { type: 'image/jpeg' })
}
