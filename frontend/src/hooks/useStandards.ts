import { useEffect, useState } from 'react'
import { api } from '../services/api'
import type { Standards } from '../types/api'

let cached: Promise<Standards> | null = null

/** The shared 0–4 anchors from the backend (the same ones the AI is given). Loaded once per page. */
export function useStandards(): Standards | null {
  const [standards, setStandards] = useState<Standards | null>(null)
  useEffect(() => {
    let alive = true
    cached ??= api.standards()
    cached.then((s) => alive && setStandards(s)).catch(() => {
      cached = null
    })
    return () => {
      alive = false
    }
  }, [])
  return standards
}
