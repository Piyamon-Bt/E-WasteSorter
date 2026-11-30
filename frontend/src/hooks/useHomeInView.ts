import { useEffect, useState } from 'react'

/** True while the home hero (#home) still fills at least half of the screen. */
export function useHomeInView(): boolean {
  const [inView, setInView] = useState(() => window.location.hash === '')

  useEffect(() => {
    const update = () => {
      const el = document.getElementById('home')
      setInView(!!el && el.getBoundingClientRect().bottom > window.innerHeight / 2)
    }
    update()
    window.addEventListener('scroll', update, { passive: true })
    window.addEventListener('resize', update)
    return () => {
      window.removeEventListener('scroll', update)
      window.removeEventListener('resize', update)
    }
  }, [])

  return inView
}
