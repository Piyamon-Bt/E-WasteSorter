/** The small filled triangle a native dropdown shows. Used where the summary is a flex row, which hides the native one. */
export function Caret({ className = '' }: { className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 10 10" className={`size-2.5 shrink-0 fill-current transition-transform ${className}`}>
      <path d="M2 0.5 9 5 2 9.5z" />
    </svg>
  )
}
