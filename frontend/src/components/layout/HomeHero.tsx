import { ArrowRight } from 'lucide-react'
import { useLayoutEffect, useRef, useState } from 'react'
import { useBackend } from '../../state/Backend'
import { useNavigation } from '../../state/Navigation'
import { DEMO } from '../../lib/demo'
import { Button } from '../ui/Button'
import { DemoNotice } from './DemoNotice'

const HERO_IMAGE = '/assets/images/home-hero.webp'

const STEPS = ['Photograph your device', 'Run simple checks', 'Compare reuse, resale and repair']

/**
 * Opening block at the top of the page, sized to exactly fill the visible screen below the
 * header and mode banner. The illustration is a decorative background that shrinks to fit
 * the space left under the text; multiply blending hides its near-white edge.
 * "Start assessment" scrolls down to step 01 on the same page. On desktop it spans the full
 * width, because the sidebar is hidden while the hero is on screen.
 */
export function HomeHero() {
  const { goToSection } = useNavigation()
  const { status, isMock, health } = useBackend()
  const ref = useRef<HTMLElement>(null)
  const [offset, setOffset] = useState(0)

  // Height = viewport minus whatever sits above the hero (mobile header, mode banner).
  // Re-measured when the banner above changes size, e.g. once the backend mode has loaded.
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    const measure = () => setOffset(el.getBoundingClientRect().top + window.scrollY)
    measure()
    const observer = new ResizeObserver(measure)
    if (el.previousElementSibling) observer.observe(el.previousElementSibling)
    observer.observe(document.body) // also catches layout changes above the hero that the banner alone misses
    window.addEventListener('resize', measure)
    return () => {
      observer.disconnect()
      window.removeEventListener('resize', measure)
    }
  }, [])

  // The mode banner above changes height once the backend status is known.
  useLayoutEffect(() => {
    if (ref.current) setOffset(ref.current.getBoundingClientRect().top + window.scrollY)
  }, [status, isMock])

  return (
    <section
      ref={ref}
      id="home"
      aria-labelledby="home-heading"
      data-print="hide"
      style={{ height: `calc(100svh - ${offset}px)` }}
      className="relative z-[1] flex min-h-[520px] flex-col overflow-hidden bg-white lg:-ml-[var(--sidebar-w)]"
    >
      <div className="mx-auto flex w-full max-w-3xl shrink-0 flex-col items-center px-6 pt-8 text-center sm:pt-14">
        <h1
          id="home-heading"
          className="flex items-center gap-[0.3em] text-[clamp(1.85rem,1.4rem+2.4vw,3.1rem)] leading-[1.1] font-semibold tracking-[-0.02em] text-ink"
        >
          <img src="/assets/images/respark-wordmark.svg" alt="ReSpark" className="h-[1.1em] w-auto" />
        </h1>
        <h2>AI-Powered E-Waste Sorter</h2>
        <h2>Assess your device. Discover its next life.</h2>
        <ol className="mt-6 flex flex-wrap justify-center gap-x-5 gap-y-2 text-[14px] text-ink" aria-label="How it works">
          {STEPS.map((step, i) => (
            <li key={step} className="flex items-center gap-2">
              <span className="flex size-6 items-center justify-center rounded-full bg-accent text-[12px] font-medium text-white tabular-nums">
                {i + 1}
              </span>
              {step}
            </li>
          ))}
        </ol>
        {(DEMO || health?.demo) && <DemoNotice />}
        <Button className="mt-6 px-7" onClick={() => goToSection('device')}>
          Start assessment <ArrowRight aria-hidden className="size-4" />
        </Button>
      </div>
      <div
        aria-hidden
        className="pointer-events-none mt-4 min-h-0 flex-1 bg-contain bg-bottom bg-no-repeat mix-blend-multiply"
        style={{ backgroundImage: `url(${HERO_IMAGE})` }}
      />
    </section>
  )
}
