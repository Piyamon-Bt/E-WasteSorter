import { useHomeInView } from '../../hooks/useHomeInView'
import { ModeBadge } from './ModeBanner'
import { NavList } from './NavList'
import { StartOverDialog } from './StartOverDialog'
import { Wordmark } from './Wordmark'

/** Fixed desktop sidebar (≥1024px). Hidden while the home hero fills the screen. */
export function AppSidebar() {
  const onHome = useHomeInView()
  return (
    <aside
      data-print="hide"
      inert={onHome}
      className={`fixed inset-y-0 left-0 z-30 hidden w-[var(--sidebar-w)] flex-col border-r border-line bg-white px-5 py-8 transition-[transform,opacity] duration-300 ease-out motion-reduce:transition-none lg:flex ${
        onHome ? 'pointer-events-none -translate-x-full opacity-0' : ''
      }`}
    >
      <Wordmark />
      <nav aria-label="Assessment sections" className="mt-12 -ml-4">
        <NavList />
      </nav>
      <div className="mt-auto flex flex-col items-start gap-3">
        <ModeBadge />
        <StartOverDialog />
      </div>
    </aside>
  )
}
