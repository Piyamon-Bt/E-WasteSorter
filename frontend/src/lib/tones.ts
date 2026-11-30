export type Tone = 'good' | 'warn' | 'bad' | 'neutral'

/** Shared tone classes so color always means the same thing: green good, amber caution, red problem. */
export const toneClasses: Record<Tone, { pill: string; text: string; dot: string; border: string; tile: string }> = {
  good: { pill: 'bg-success-soft text-success', text: 'text-success', dot: 'bg-success', border: 'border-l-success', tile: 'bg-success-soft' },
  warn: { pill: 'bg-warning-soft text-warning', text: 'text-warning', dot: 'bg-warning', border: 'border-l-warning', tile: 'bg-warning-soft' },
  bad: { pill: 'bg-danger-soft text-danger', text: 'text-danger', dot: 'bg-danger', border: 'border-l-danger', tile: 'bg-danger-soft' },
  neutral: { pill: 'bg-faint text-muted', text: 'text-muted', dot: 'bg-neutral-400', border: 'border-l-line', tile: 'bg-faint' },
}
