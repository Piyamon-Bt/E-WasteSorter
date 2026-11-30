import type { ReactNode } from 'react'
import { toneClasses, type Tone } from '../../lib/tones'

/** Small colored label. The text always states the meaning; color only reinforces it. */
export function StatusPill({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[12px] font-medium whitespace-nowrap ${toneClasses[tone].pill}`}>
      <span aria-hidden className={`size-1.5 rounded-full ${toneClasses[tone].dot}`} />
      {children}
    </span>
  )
}
