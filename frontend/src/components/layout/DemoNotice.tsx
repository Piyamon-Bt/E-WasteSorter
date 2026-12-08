import { CheckCircle2, FlaskConical } from 'lucide-react'

/** Plain-language notice on the home screen of the public demo: what is real and what is a sample. */
export function DemoNotice() {
  return (
    <aside
      aria-label="About this demo"
      className="mt-5 w-full max-w-xl rounded-lg border border-warning/40 bg-warning-soft px-4 py-3 text-left text-[14px] text-ink"
    >
      <p className="flex items-center gap-2 font-medium">
        <FlaskConical aria-hidden className="size-4 shrink-0 text-warning" /> This is a demo to try the app
      </p>
      <ul className="mt-2 space-y-1.5">
        <li className="flex gap-2">
          <CheckCircle2 aria-hidden className="mt-0.5 size-4 shrink-0 text-success" />
          <span>
            <strong className="font-medium">Works for real:</strong> the photo sharpness check, the damage levels, the grade
            and the repair advice.
          </span>
        </li>
        <li className="flex gap-2">
          <FlaskConical aria-hidden className="mt-0.5 size-4 shrink-0 text-warning" />
          <span>
            <strong className="font-medium">Sample results only:</strong> the AI damage check, prices and nearby shops. They
            show made-up examples, not results for your device, because the AI and Google Maps services are turned off here.
          </span>
        </li>
      </ul>
      <p className="mt-2 text-[13px] text-muted">Your photos are only checked and are not saved.</p>
    </aside>
  )
}
