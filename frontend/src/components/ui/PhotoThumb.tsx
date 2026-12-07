import { ImageOff } from 'lucide-react'
import type { SlotPhoto } from '../../types/assessment'

/** A user photo, or its file name when this browser cannot display the format (e.g. HEIC). */
export function PhotoThumb({ photo, alt, className }: { photo: SlotPhoto; alt: string; className: string }) {
  if (photo.preview) return <img src={photo.url} alt={alt} className={className} />
  return (
    <div role="img" aria-label={`${alt} (no preview)`} className={`${className} flex flex-col items-center justify-center gap-1 bg-faint p-2 text-center`}>
      <ImageOff aria-hidden className="size-4 text-muted" />
      <span className="max-w-full truncate text-[12px] text-ink">{photo.file.name}</span>
      <span className="text-[11px] text-muted">Preview not available in this browser</span>
    </div>
  )
}
