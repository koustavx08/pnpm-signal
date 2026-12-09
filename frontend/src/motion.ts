import { useEffect, useRef, useState } from 'react'

/** One place for the motion vocabulary; mirrored as CSS custom properties in styles/tokens.css. */
export const MOTION = { fast: 150, base: 240, slow: 700, ease: 'cubic-bezier(0.16, 1, 0.3, 1)' } as const

export const prefersReducedMotion = () => typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches

/** Eases a displayed number toward `target` (exponential ease-out). Snaps when motion is reduced. */
export function useCountUp(target: number | null, ms = 800): number | null {
  const [v, setV] = useState<number | null>(target)
  const cur = useRef<number | null>(target)
  useEffect(() => {
    let raf = 0
    if (target == null || cur.current == null || prefersReducedMotion()) {
      cur.current = target
      raf = requestAnimationFrame(() => setV(target)) // snap (first value, no value, reduced motion); set from a frame, not the effect body
      return () => cancelAnimationFrame(raf)
    }
    const a = cur.current
    const t0 = performance.now()
    const tick = (t: number) => {
      const k = Math.min(1, (t - t0) / ms)
      cur.current = a + (target - a) * (1 - Math.pow(1 - k, 4))
      setV(cur.current)
      if (k < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [target, ms])
  return v
}

/** Adds `.in` once the element enters the viewport. Content stays visible unless the page opted in with `.js`. */
export function useReveal<T extends HTMLElement>(threshold = 0.2) {
  const ref = useRef<T>(null)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    if (prefersReducedMotion() || !('IntersectionObserver' in window)) {
      el.classList.add('in')
      return
    }
    const io = new IntersectionObserver(
      (es) =>
        es.forEach((e) => {
          if (e.isIntersecting) {
            e.target.classList.add('in')
            io.disconnect()
          }
        }),
      { threshold },
    )
    io.observe(el)
    return () => io.disconnect()
  }, [threshold])
  return ref
}

/** 0..1 progress of a tall section through its sticky stage. rAF-throttled, passive. */
export function useScrollProgress<T extends HTMLElement>() {
  const ref = useRef<T>(null)
  const [p, setP] = useState(0)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    let raf = 0
    const read = () => {
      raf = 0
      if (!el.offsetParent) return // hidden by media query: nothing to measure
      const r = el.getBoundingClientRect()
      const span = r.height - window.innerHeight
      setP(span > 0 ? Math.max(0, Math.min(1, -r.top / span)) : 0)
    }
    const on = () => {
      if (!raf) raf = requestAnimationFrame(read)
    }
    read()
    window.addEventListener('scroll', on, { passive: true })
    window.addEventListener('resize', on)
    return () => {
      window.removeEventListener('scroll', on)
      window.removeEventListener('resize', on)
      if (raf) cancelAnimationFrame(raf)
    }
  }, [])
  return [ref, p] as const
}

/** SHA-256 hex of a string (real hash, shown in the walk). */
export async function sha256Hex(s: string): Promise<string> {
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s))
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('')
}

/** Text that resolves out of noise the first time it scrolls into view. Final text is always in aria-label and the no-JS/reduced-motion path. */
export function useScramble<T extends HTMLElement>(text: string) {
  const ref = useRef<T>(null)
  const [out, setOut] = useState(text)
  useEffect(() => {
    const el = ref.current
    if (!el || prefersReducedMotion() || !('IntersectionObserver' in window)) return
    const pool = '+×·/0123456789:'
    const noise = (k: number) =>
      [...text].map((c, i) => (c === ' ' || c === '\n' || i / text.length < k ? c : pool[Math.floor(Math.random() * pool.length)])).join('')
    setOut(noise(0))
    let raf = 0
    const io = new IntersectionObserver(
      ([e]) => {
        if (!e.isIntersecting) return
        io.disconnect()
        const t0 = performance.now()
        const tick = (t: number) => {
          const k = Math.min(1, (t - t0) / 1100)
          setOut(k >= 1 ? text : noise(k))
          if (k < 1) raf = requestAnimationFrame(tick)
        }
        raf = requestAnimationFrame(tick)
      },
      { threshold: 0.4 },
    )
    io.observe(el)
    return () => {
      io.disconnect()
      cancelAnimationFrame(raf)
    }
  }, [text])
  return [ref, out] as const
}
