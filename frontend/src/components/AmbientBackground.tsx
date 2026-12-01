import { useEffect, useRef, useSyncExternalStore } from 'react'

interface Particle {
  x: number
  y: number
  vx: number
  vy: number
  baseVx: number
  baseVy: number
  radius: number
  tone: 0 | 1 | 2
  alpha: number
  phase: number
  pulseSpeed: number
}

const PARTICLE_COUNT = 38
const LINK_DISTANCE = 135
const POINTER_RADIUS = 145
const WRAP_MARGIN = 24

const LIGHT_TONES: readonly [string, string, string] = [
  '23, 102, 95', // brand teal
  '79, 70, 229', // soft indigo
  '99, 116, 115', // warm slate
]

const DARK_TONES: readonly [string, string, string] = [
  '47, 165, 148', // luminous teal
  '129, 140, 248', // soft indigo
  '139, 160, 159', // cool slate
]

function subscribeReducedMotion(callback: () => void): () => void {
  if (typeof window === 'undefined' || !window.matchMedia) return () => {}
  const media = window.matchMedia('(prefers-reduced-motion: reduce)')
  media.addEventListener('change', callback)
  return () => media.removeEventListener('change', callback)
}

function getReducedMotion(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return false
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

function createParticles(width: number, height: number): Particle[] {
  const particles: Particle[] = []
  for (let i = 0; i < PARTICLE_COUNT; i++) {
    const angle = Math.random() * Math.PI * 2
    const speed = 7 + Math.random() * 11
    const baseVx = Math.cos(angle) * speed
    const baseVy = Math.sin(angle) * speed
    const tone = (i % 3) as 0 | 1 | 2
    particles.push({
      x: Math.random() * width,
      y: Math.random() * height,
      vx: baseVx,
      vy: baseVy,
      baseVx,
      baseVy,
      radius: 1.35 + Math.random() * 1.45,
      tone,
      alpha: 0.28 + Math.random() * 0.24,
      phase: Math.random() * Math.PI * 2,
      pulseSpeed: 0.4 + Math.random() * 0.55,
    })
  }
  return particles
}

export function AmbientBackground({ enabled = true }: { enabled?: boolean }) {
  const reducedMotion = useSyncExternalStore(
    subscribeReducedMotion,
    getReducedMotion,
    () => false,
  )
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const glowARef = useRef<HTMLDivElement | null>(null)
  const glowBRef = useRef<HTMLDivElement | null>(null)
  const glowCRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    if (!enabled || reducedMotion) return
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    let width = window.innerWidth
    let height = window.innerHeight
    let isDark = document.documentElement.classList.contains('dark')
    const particles = createParticles(width, height)

    const pointer = { x: 0, y: 0, active: false }

    const resize = () => {
      const prevWidth = width || 1
      const prevHeight = height || 1
      width = window.innerWidth
      height = window.innerHeight
      const dpr = Math.min(window.devicePixelRatio || 1, 2)
      canvas.width = Math.round(width * dpr)
      canvas.height = Math.round(height * dpr)
      canvas.style.width = `${width}px`
      canvas.style.height = `${height}px`
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)

      const scaleX = width / prevWidth
      const scaleY = height / prevHeight
      for (const p of particles) {
        p.x = Math.max(-WRAP_MARGIN, Math.min(width + WRAP_MARGIN, p.x * scaleX))
        p.y = Math.max(-WRAP_MARGIN, Math.min(height + WRAP_MARGIN, p.y * scaleY))
      }
    }

    resize()

    const themeObserver = new MutationObserver(() => {
      isDark = document.documentElement.classList.contains('dark')
    })
    themeObserver.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ['class'],
    })

    const onPointerMove = (event: PointerEvent) => {
      if (event.pointerType === 'touch') return
      pointer.x = event.clientX
      pointer.y = event.clientY
      pointer.active = true
    }

    const onPointerLeave = () => {
      pointer.active = false
    }

    let rafId = 0
    let lastTime = 0
    let elapsed = 0

    const draw = (now: number) => {
      if (document.hidden) {
        rafId = 0
        return
      }

      const dt = lastTime === 0 ? 0.016 : Math.min((now - lastTime) / 1000, 0.05)
      lastTime = now
      elapsed += dt

      // Gently drift the three aurora glow layers on the GPU compositor.
      if (glowARef.current) {
        const dx = Math.sin(elapsed * 0.14) * 34
        const dy = Math.cos(elapsed * 0.11) * 26
        glowARef.current.style.transform = `translate3d(${dx.toFixed(2)}px, ${dy.toFixed(2)}px, 0)`
      }
      if (glowBRef.current) {
        const dx = Math.cos(elapsed * 0.12 + 1.4) * 38
        const dy = Math.sin(elapsed * 0.1 + 0.6) * 28
        glowBRef.current.style.transform = `translate3d(${dx.toFixed(2)}px, ${dy.toFixed(2)}px, 0)`
      }
      if (glowCRef.current) {
        const dx = Math.sin(elapsed * 0.09 + 2.8) * 28
        const dy = Math.cos(elapsed * 0.13 + 1.9) * 22
        glowCRef.current.style.transform = `translate3d(${dx.toFixed(2)}px, ${dy.toFixed(2)}px, 0)`
      }

      ctx.clearRect(0, 0, width, height)

      const tones = isDark ? DARK_TONES : LIGHT_TONES
      const lineRgb = isDark ? '92, 194, 179' : '23, 102, 95'
      const maxLineAlpha = isDark ? 0.15 : 0.1
      const alphaScale = isDark ? 1.15 : 0.85

      // Update particle positions with calm pointer repulsion and velocity damping.
      for (const p of particles) {
        if (pointer.active) {
          const dx = p.x - pointer.x
          const dy = p.y - pointer.y
          const distSq = dx * dx + dy * dy
          if (distSq > 0.01 && distSq < POINTER_RADIUS * POINTER_RADIUS) {
            const dist = Math.sqrt(distSq)
            const strength = (1 - dist / POINTER_RADIUS) * 48
            p.vx += (dx / dist) * strength * dt
            p.vy += (dy / dist) * strength * dt
          }
        }

        // Relax gently back toward base drift velocity.
        const relax = Math.min(1, dt * 1.6)
        p.vx += (p.baseVx - p.vx) * relax
        p.vy += (p.baseVy - p.vy) * relax

        p.x += p.vx * dt
        p.y += p.vy * dt

        if (p.x < -WRAP_MARGIN) p.x = width + WRAP_MARGIN
        else if (p.x > width + WRAP_MARGIN) p.x = -WRAP_MARGIN

        if (p.y < -WRAP_MARGIN) p.y = height + WRAP_MARGIN
        else if (p.y > height + WRAP_MARGIN) p.y = -WRAP_MARGIN
      }

      // Draw faint constellation lines between nearby particles.
      ctx.lineWidth = 0.8
      const linkDistSq = LINK_DISTANCE * LINK_DISTANCE
      for (let i = 0; i < particles.length; i++) {
        const a = particles[i]
        for (let j = i + 1; j < particles.length; j++) {
          const b = particles[j]
          const dx = a.x - b.x
          const dy = a.y - b.y
          const distSq = dx * dx + dy * dy
          if (distSq < linkDistSq) {
            const ratio = 1 - Math.sqrt(distSq) / LINK_DISTANCE
            const lineAlpha = ratio * ratio * maxLineAlpha
            if (lineAlpha > 0.004) {
              ctx.strokeStyle = `rgba(${lineRgb}, ${lineAlpha.toFixed(3)})`
              ctx.beginPath()
              ctx.moveTo(a.x, a.y)
              ctx.lineTo(b.x, b.y)
              ctx.stroke()
            }
          }
        }
      }

      // Draw soft floating particles.
      for (const p of particles) {
        const pulse = 0.8 + 0.2 * Math.sin(elapsed * p.pulseSpeed + p.phase)
        const a = Math.min(0.7, p.alpha * alphaScale * pulse)
        ctx.fillStyle = `rgba(${tones[p.tone]}, ${a.toFixed(3)})`
        ctx.beginPath()
        ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2)
        ctx.fill()
      }

      rafId = window.requestAnimationFrame(draw)
    }

    const start = () => {
      if (!rafId && !document.hidden) {
        lastTime = 0
        rafId = window.requestAnimationFrame(draw)
      }
    }

    const onVisibilityChange = () => {
      if (document.hidden) {
        if (rafId) {
          window.cancelAnimationFrame(rafId)
          rafId = 0
        }
      } else {
        start()
      }
    }

    window.addEventListener('resize', resize, { passive: true })
    window.addEventListener('pointermove', onPointerMove, { passive: true })
    window.addEventListener('pointerleave', onPointerLeave)
    window.addEventListener('blur', onPointerLeave)
    document.addEventListener('visibilitychange', onVisibilityChange)

    start()

    return () => {
      if (rafId) window.cancelAnimationFrame(rafId)
      themeObserver.disconnect()
      window.removeEventListener('resize', resize)
      window.removeEventListener('pointermove', onPointerMove)
      window.removeEventListener('pointerleave', onPointerLeave)
      window.removeEventListener('blur', onPointerLeave)
      document.removeEventListener('visibilitychange', onVisibilityChange)
    }
  }, [enabled, reducedMotion])

  if (!enabled) return null

  return (
    <div
      aria-hidden="true"
      className="fixed inset-0 -z-10 pointer-events-none overflow-hidden"
    >
      {/* Top-left teal aurora glow */}
      <div
        ref={glowARef}
        className="absolute -top-44 -left-40 h-[36rem] w-[36rem] rounded-full opacity-[0.09] dark:opacity-[0.16] will-change-transform"
        style={{
          background:
            'radial-gradient(circle, var(--color-brand) 0%, transparent 68%)',
        }}
      />
      {/* Bottom-right indigo aurora glow */}
      <div
        ref={glowBRef}
        className="absolute -right-40 -bottom-48 h-[38rem] w-[38rem] rounded-full opacity-[0.08] dark:opacity-[0.14] will-change-transform"
        style={{
          background:
            'radial-gradient(circle, #4f46e5 0%, transparent 68%)',
        }}
      />
      {/* Mid-right soft teal-slate secondary glow */}
      <div
        ref={glowCRef}
        className="absolute top-1/3 left-1/2 h-[30rem] w-[30rem] -translate-x-1/2 rounded-full opacity-[0.07] dark:opacity-[0.13] will-change-transform"
        style={{
          background:
            'radial-gradient(circle, var(--color-indigo-500) 0%, transparent 70%)',
        }}
      />
      {!reducedMotion && <canvas ref={canvasRef} className="absolute inset-0" />}
    </div>
  )
}
