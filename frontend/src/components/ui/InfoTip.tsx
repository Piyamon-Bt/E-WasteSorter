import { CircleHelp } from 'lucide-react'
import { useId, useState } from 'react'
import { glossary, type GlossaryKey } from '../../content/glossary'

/** Small (?) that reveals a plain-language explanation of a term. Keeps the page quiet until asked. */
export function InfoTip({ term, label }: { term: GlossaryKey; label: string }) {
  const [open, setOpen] = useState(false)
  const id = useId()
  return (
    <span className="relative inline-flex align-middle">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={id}
        aria-label={`What does “${label}” mean?`}
        onClick={() => setOpen(!open)}
        onBlur={() => setOpen(false)}
        onKeyDown={(e) => e.key === 'Escape' && setOpen(false)}
        className="inline-flex size-6 items-center justify-center rounded-full text-muted hover:text-ink focus-visible:outline-2 focus-visible:outline-accent"
      >
        <CircleHelp aria-hidden className="size-4" />
      </button>
      {open && (
        <span
          id={id}
          role="note"
          className="absolute top-7 left-1/2 z-20 w-64 -translate-x-1/2 rounded-md border border-line bg-white p-3 text-left text-[13px] leading-snug font-normal tracking-normal text-ink normal-case shadow-sm"
        >
          {glossary[term]}
        </span>
      )}
    </span>
  )
}
