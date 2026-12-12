import { Loader2 } from 'lucide-react'

/** A spinner, a label and grey placeholder bars for a part of the page that is still being worked out. */
export function Loading({ label, bars = 3 }: { label: string; bars?: number }) {
  return (
    <div role="status" aria-live="polite" className="space-y-3">
      <p className="flex items-center gap-2 text-[15px] text-muted">
        <Loader2 aria-hidden className="size-4 animate-spin motion-reduce:animate-none" />
        {label}
      </p>
      {Array.from({ length: bars }, (_, i) => (
        <div
          key={i}
          aria-hidden
          className="h-4 animate-pulse rounded bg-faint motion-reduce:animate-none"
          style={{ width: `${90 - i * 18}%` }}
        />
      ))}
    </div>
  )
}
