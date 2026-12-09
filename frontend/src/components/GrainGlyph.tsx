import { useEffect, useRef } from 'react'

/** A giant "%" that dissolves into drifting dots, drawn procedurally (seeded). No image file involved. */
export function GrainGlyph() {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const c = ref.current
    if (!c) return
    let dead = false
    const draw = () => {
      if (dead) return
      const w = c.clientWidth
      const h = c.clientHeight
      if (!w || !h) return
      const dpr = Math.min(2, window.devicePixelRatio || 1)
      c.width = w * dpr
      c.height = h * dpr
      const g = c.getContext('2d')
      if (!g) return
      g.scale(dpr, dpr)
      const off = document.createElement('canvas')
      off.width = w
      off.height = h
      const o = off.getContext('2d', { willReadFrequently: true })
      if (!o) return
      const size = Math.min(h * 0.62, w * 0.75)
      o.font = `700 ${size}px "Martian Mono Variable", monospace`
      o.textBaseline = 'top'
      o.fillText('%', w * 0.08, h * 0.03)
      const px = o.getImageData(0, 0, w, h).data
      let s = 11
      const rnd = () => (s = (s * 1664525 + 1013904223) >>> 0) / 4294967296
      const step = 3
      for (let y = 0; y < h; y += step) {
        for (let x = 0; x < w; x += step) {
          if (px[(y * w + x) * 4 + 3] < 140) continue
          const fade = x / w // dissolve toward the right
          if (rnd() < fade * 1.1) {
            // detach: drift right and scatter
            const dx = rnd() * w * 0.35 * fade
            g.fillStyle = `rgba(245,245,247,${0.15 + rnd() * 0.5})`
            g.fillRect(x + dx, y + (rnd() - 0.5) * 18 * fade, 1.4, 1.4)
          } else {
            g.fillStyle = `rgba(245,245,247,${0.55 + rnd() * 0.45})`
            g.fillRect(x, y, 2, 2)
          }
        }
      }
    }
    void document.fonts.load('700 40px "Martian Mono Variable"').then(draw, draw)
    return () => {
      dead = true
    }
  }, [])
  return <canvas ref={ref} className="grain-cloud" aria-hidden="true" />
}
