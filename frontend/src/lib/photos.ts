import { api } from '../services/api'
import { DEMO, shrinkPhoto } from './demo'
import type { SlotPhoto } from '../types/assessment'

export const MAX_BYTES = 10 * 1024 * 1024
// Supported: JPEG/JPG, PNG, WebP and HEIC/HEIF (iPhone default). Including non-standard MIME
// names some systems report. The backend decodes every file and is the final check.
export const ACCEPTED_TYPES = ['image/jpeg', 'image/jpg', 'image/pjpeg', 'image/png', 'image/x-png', 'image/webp']
export const HEIC_TYPES = ['image/heic', 'image/heif', 'image/heic-sequence', 'image/heif-sequence']
export const ACCEPT_ATTR =
  '.jpg,.jpeg,.jpe,.jfif,.png,.webp,.heic,.heif,image/jpeg,image/png,image/webp,image/heic,image/heif'

const EXT = /\.(jpe?g|jpe|jfif|png|webp)$/i
const HEIC_EXT = /\.(heic|heif)$/i

/**
 * 'standard' (browser-viewable), 'heic' (may not be viewable here) or 'unsupported'.
 * A known extension is enough: some systems send a generic or empty MIME type
 * (e.g. "application/octet-stream" for IMG_0001.JPG).
 */
export function photoKind(file: Pick<File, 'name' | 'type'>): 'standard' | 'heic' | 'unsupported' {
  const type = file.type.toLowerCase()
  if (HEIC_TYPES.includes(type) || HEIC_EXT.test(file.name)) return 'heic'
  if (ACCEPTED_TYPES.includes(type) || EXT.test(file.name)) return 'standard'
  return 'unsupported'
}

function formatSize(bytes: number) {
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function decode(url: string): Promise<{ width: number; height: number }> {
  const img = new Image()
  img.src = url
  return img.decode().then(() => ({ width: img.naturalWidth, height: img.naturalHeight }))
}

export interface PhotoDeps {
  decode(url: string): Promise<{ width: number; height: number }>
  /** Server-made JPEG preview for files this browser cannot display. */
  preview(file: File): Promise<Blob>
  /** Demo build only: a smaller copy to upload (the demo host limits request size). */
  shrink?(file: File, url: string, width: number, height: number): Promise<File>
}

const defaultDeps: PhotoDeps = { decode, preview: (file) => api.preview(file), shrink: DEMO ? shrinkPhoto : undefined }

/**
 * Browser-side checks: type, size and decodability. The backend repeats these and
 * also checks resolution and exposure. HEIC files the browser cannot display are kept
 * without a preview and checked by the backend. Rejected files never keep an object URL.
 */
export async function preparePhoto(
  file: File,
  slot: string,
  deps: PhotoDeps = defaultDeps,
): Promise<{ photo?: SlotPhoto; error?: string }> {
  const kind = photoKind(file)
  if (kind === 'unsupported') return { error: `“${file.name}” is not a supported format. Use JPG, PNG, WebP or HEIC.` }
  if (file.size > MAX_BYTES) {
    return { error: `“${file.name}” is ${formatSize(file.size)}. The maximum is 10 MB per photo.` }
  }
  const url = URL.createObjectURL(file)
  try {
    const { width, height } = await deps.decode(url)
    const upload = deps.shrink ? await deps.shrink(file, url, width, height).catch(() => file) : file
    return { photo: { id: crypto.randomUUID(), file: upload, url, slot, width, height, preview: true } }
  } catch {
    if (kind === 'heic') {
      // Most browsers other than Safari cannot show HEIC. Show a JPEG preview made by the backend;
      // the original file is still what gets analyzed. `url` is then the preview's object URL.
      URL.revokeObjectURL(url)
      try {
        const previewUrl = URL.createObjectURL(await deps.preview(file))
        try {
          const { width, height } = await deps.decode(previewUrl)
          // Demo build: upload the smaller JPEG preview instead of the large HEIC original.
          const upload = deps.shrink ? await deps.shrink(file, previewUrl, width, height).catch(() => file) : file
          return { photo: { id: crypto.randomUUID(), file: upload, url: previewUrl, slot, width, height, preview: true } }
        } catch {
          URL.revokeObjectURL(previewUrl)
        }
      } catch {
        // Backend unavailable: keep the file without a preview; it is checked again on analysis.
      }
      return { photo: { id: crypto.randomUUID(), file, url: URL.createObjectURL(file), slot, width: 0, height: 0, preview: false } }
    }
    URL.revokeObjectURL(url)
    return { error: `“${file.name}” could not be read as an image. Try another file.` }
  }
}

export async function preparePhotos(files: File[], slot: string, limit: number, deps: PhotoDeps = defaultDeps) {
  const photos: SlotPhoto[] = []
  const errors: string[] = []
  for (const file of files) {
    if (photos.length >= limit) {
      errors.push(`“${file.name}” was not added: the limit is ${limit} extra photos.`)
      continue
    }
    const { photo, error } = await preparePhoto(file, slot, deps)
    if (photo) photos.push(photo)
    if (error) errors.push(error)
  }
  return { photos, errors }
}
