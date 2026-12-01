import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import { AmbientMusicEngine } from './ambientMusic'
import { toast } from './toast'

export type TimerMode = 'study' | 'break'

const STORAGE_KEYS = {
  musicEnabled: 'chapterlab-music-enabled',
  musicVolume: 'chapterlab-music-volume',
  studyMins: 'chapterlab-study-mins',
  breakMins: 'chapterlab-break-mins',
  motionBg: 'chapterlab-motion-bg',
} as const

function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, Math.round(value)))
}

function readBool(key: string, fallback: boolean): boolean {
  try {
    const raw = window.localStorage.getItem(key)
    if (raw === 'true') return true
    if (raw === 'false') return false
  } catch {
    // ignore storage errors
  }
  return fallback
}

function readInt(key: string, fallback: number, min: number, max: number): number {
  try {
    const raw = window.localStorage.getItem(key)
    if (raw !== null) {
      const parsed = Number(raw)
      if (Number.isFinite(parsed)) return clamp(parsed, min, max)
    }
  } catch {
    // ignore storage errors
  }
  return fallback
}

function writeStorage(key: string, value: string): void {
  try {
    window.localStorage.setItem(key, value)
  } catch {
    // ignore storage errors
  }
}

// oxlint-disable-next-line react/only-export-components -- helper lives beside its provider
export function formatTimer(seconds: number): string {
  const safe = Math.max(0, Math.floor(seconds))
  const m = Math.floor(safe / 60)
  const s = safe % 60
  return `${m}:${String(s).padStart(2, '0')}`
}

/**
 * Plays a gentle 3-note ascending bell-like chime (C5 -> E5 -> G5)
 * using the Web Audio API (~1.2s total, zero external files).
 */
// oxlint-disable-next-line react/only-export-components -- helper lives beside its provider
export function playChime(): void {
  try {
    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext
    if (!AudioCtx) return

    const ctx = new AudioCtx()
    if (ctx.state === 'suspended') {
      void ctx.resume().catch(() => {})
    }

    const notes = [523.25, 659.25, 783.99] // C5, E5, G5
    const baseTime = ctx.currentTime + 0.02

    notes.forEach((freq, idx) => {
      const start = baseTime + idx * 0.22
      const duration = 0.72

      const osc = ctx.createOscillator()
      osc.type = 'sine'
      osc.frequency.setValueAtTime(freq, start)

      const gain = ctx.createGain()
      gain.gain.setValueAtTime(0.0001, start)
      gain.gain.linearRampToValueAtTime(0.14, start + 0.02)
      gain.gain.exponentialRampToValueAtTime(0.0001, start + duration)

      osc.connect(gain)
      gain.connect(ctx.destination)

      osc.start(start)
      osc.stop(start + duration + 0.04)
    })

    window.setTimeout(() => {
      void ctx.close().catch(() => {})
    }, 1450)
  } catch {
    // ignore audio errors in restricted environments
  }
}

export interface StudyAtmosphereContextValue {
  // Lo-fi music
  musicEnabled: boolean
  setMusicEnabled: (enabled: boolean) => void
  toggleMusic: () => void
  volume: number
  setVolume: (next: number) => void
  // Pomodoro timer
  timerMode: TimerMode
  setTimerMode: (mode: TimerMode) => void
  studyMinutes: number
  setStudyMinutes: (mins: number) => void
  breakMinutes: number
  setBreakMinutes: (mins: number) => void
  remaining: number
  running: boolean
  toggleTimer: () => void
  resetTimer: () => void
  // Moving ambient background
  motionBg: boolean
  setMotionBg: (enabled: boolean) => void
  toggleMotionBg: () => void
}

const StudyAtmosphereContext = createContext<StudyAtmosphereContextValue | null>(null)

export function StudyAtmosphereProvider({ children }: { children: ReactNode }) {
  const [musicEnabled, setMusicEnabledState] = useState<boolean>(() =>
    readBool(STORAGE_KEYS.musicEnabled, true)
  )
  const [volume, setVolumeState] = useState<number>(() =>
    readInt(STORAGE_KEYS.musicVolume, 45, 5, 100)
  )
  const [studyMinutes, setStudyMinutesState] = useState<number>(() =>
    readInt(STORAGE_KEYS.studyMins, 25, 1, 120)
  )
  const [breakMinutes, setBreakMinutesState] = useState<number>(() =>
    readInt(STORAGE_KEYS.breakMins, 5, 1, 60)
  )
  const [timerMode, setTimerModeState] = useState<TimerMode>('study')
  const [remaining, setRemaining] = useState<number>(() =>
    readInt(STORAGE_KEYS.studyMins, 25, 1, 120) * 60
  )
  const [running, setRunning] = useState<boolean>(false)
  const [motionBg, setMotionBgState] = useState<boolean>(() =>
    readBool(STORAGE_KEYS.motionBg, true)
  )

  const engineRef = useRef<AmbientMusicEngine | null>(null)
  const musicEnabledRef = useRef(musicEnabled)
  const volumeRef = useRef(volume)
  const timerModeRef = useRef(timerMode)
  const studyMinutesRef = useRef(studyMinutes)
  const breakMinutesRef = useRef(breakMinutes)
  const remainingRef = useRef(remaining)
  const runningRef = useRef(running)

  const getEngine = useCallback((): AmbientMusicEngine => {
    if (!engineRef.current) {
      engineRef.current = new AmbientMusicEngine()
    }
    return engineRef.current
  }, [])

  // Stop audio cleanly on unmount
  useEffect(() => {
    return () => {
      engineRef.current?.stop()
      engineRef.current = null
    }
  }, [])

  // Auto-start ambient music smoothly on first user gesture when enabled
  useEffect(() => {
    if (!musicEnabled) {
      engineRef.current?.stop()
      return
    }

    const engine = getEngine()
    engine.setVolume(volumeRef.current / 100)
    if (engine.isPlaying()) return

    const unlock = () => {
      if (!musicEnabledRef.current) return
      const currentEngine = getEngine()
      currentEngine.setVolume(volumeRef.current / 100)
      if (!currentEngine.isPlaying()) {
        currentEngine.start()
      }
      window.removeEventListener('pointerdown', unlock)
      window.removeEventListener('keydown', unlock)
    }

    window.addEventListener('pointerdown', unlock, { once: true })
    window.addEventListener('keydown', unlock, { once: true })

    return () => {
      window.removeEventListener('pointerdown', unlock)
      window.removeEventListener('keydown', unlock)
    }
  }, [musicEnabled, getEngine])

  const setMusicEnabled = useCallback(
    (next: boolean) => {
      musicEnabledRef.current = next
      setMusicEnabledState(next)
      writeStorage(STORAGE_KEYS.musicEnabled, String(next))

      const engine = getEngine()
      if (next) {
        engine.setVolume(volumeRef.current / 100)
        engine.start()
      } else {
        engine.stop()
      }
    },
    [getEngine]
  )

  const toggleMusic = useCallback(() => {
    setMusicEnabled(!musicEnabledRef.current)
  }, [setMusicEnabled])

  const setVolume = useCallback((next: number) => {
    if (!Number.isFinite(next)) return
    const clamped = clamp(next, 5, 100)
    volumeRef.current = clamped
    setVolumeState(clamped)
    writeStorage(STORAGE_KEYS.musicVolume, String(clamped))
    engineRef.current?.setVolume(clamped / 100)
  }, [])

  const setTimerMode = useCallback((mode: TimerMode) => {
    timerModeRef.current = mode
    setTimerModeState(mode)
    runningRef.current = false
    setRunning(false)
    const nextSeconds = (mode === 'study' ? studyMinutesRef.current : breakMinutesRef.current) * 60
    remainingRef.current = nextSeconds
    setRemaining(nextSeconds)
  }, [])

  const setStudyMinutes = useCallback((mins: number) => {
    if (!Number.isFinite(mins)) return
    const clamped = clamp(mins, 1, 120)
    studyMinutesRef.current = clamped
    setStudyMinutesState(clamped)
    writeStorage(STORAGE_KEYS.studyMins, String(clamped))
    if (!runningRef.current && timerModeRef.current === 'study') {
      const nextSeconds = clamped * 60
      remainingRef.current = nextSeconds
      setRemaining(nextSeconds)
    }
  }, [])

  const setBreakMinutes = useCallback((mins: number) => {
    if (!Number.isFinite(mins)) return
    const clamped = clamp(mins, 1, 60)
    breakMinutesRef.current = clamped
    setBreakMinutesState(clamped)
    writeStorage(STORAGE_KEYS.breakMins, String(clamped))
    if (!runningRef.current && timerModeRef.current === 'break') {
      const nextSeconds = clamped * 60
      remainingRef.current = nextSeconds
      setRemaining(nextSeconds)
    }
  }, [])

  const toggleTimer = useCallback(() => {
    if (!runningRef.current && remainingRef.current <= 0) {
      const fullSeconds =
        (timerModeRef.current === 'study' ? studyMinutesRef.current : breakMinutesRef.current) * 60
      remainingRef.current = fullSeconds
      setRemaining(fullSeconds)
    }
    const next = !runningRef.current
    runningRef.current = next
    setRunning(next)
  }, [])

  const resetTimer = useCallback(() => {
    runningRef.current = false
    setRunning(false)
    const fullSeconds =
      (timerModeRef.current === 'study' ? studyMinutesRef.current : breakMinutesRef.current) * 60
    remainingRef.current = fullSeconds
    setRemaining(fullSeconds)
  }, [])

  // Pomodoro tick interval
  useEffect(() => {
    if (!running) return
    const intervalId = window.setInterval(() => {
      const next = remainingRef.current - 1
      if (next <= 0) {
        remainingRef.current = 0
        runningRef.current = false
        setRemaining(0)
        setRunning(false)
        playChime()
        if (timerModeRef.current === 'study') {
          toast({
            tone: 'success',
            title: 'Study session complete!',
            body: 'Time to take a short break.',
            action: { label: 'Open Study break', to: '/break' },
          })
        } else {
          toast({
            tone: 'info',
            title: 'Break time is up!',
            body: 'Ready to jump back into studying?',
            action: { label: 'Back to practice', to: '/practice' },
          })
        }
        return
      }
      remainingRef.current = next
      setRemaining(next)
    }, 1000)

    return () => window.clearInterval(intervalId)
  }, [running])

  const setMotionBg = useCallback((enabled: boolean) => {
    setMotionBgState(enabled)
    writeStorage(STORAGE_KEYS.motionBg, String(enabled))
  }, [])

  const toggleMotionBg = useCallback(() => {
    setMotionBgState((prev) => {
      const next = !prev
      writeStorage(STORAGE_KEYS.motionBg, String(next))
      return next
    })
  }, [])

  const value = useMemo<StudyAtmosphereContextValue>(
    () => ({
      musicEnabled,
      setMusicEnabled,
      toggleMusic,
      volume,
      setVolume,
      timerMode,
      setTimerMode,
      studyMinutes,
      setStudyMinutes,
      breakMinutes,
      setBreakMinutes,
      remaining,
      running,
      toggleTimer,
      resetTimer,
      motionBg,
      setMotionBg,
      toggleMotionBg,
    }),
    [
      musicEnabled,
      setMusicEnabled,
      toggleMusic,
      volume,
      setVolume,
      timerMode,
      setTimerMode,
      studyMinutes,
      setStudyMinutes,
      breakMinutes,
      setBreakMinutes,
      remaining,
      running,
      toggleTimer,
      resetTimer,
      motionBg,
      setMotionBg,
      toggleMotionBg,
    ]
  )

  return (
    <StudyAtmosphereContext.Provider value={value}>
      {children}
    </StudyAtmosphereContext.Provider>
  )
}

// oxlint-disable-next-line react/only-export-components -- hook lives beside its provider
export function useAtmosphere(): StudyAtmosphereContextValue {
  const ctx = useContext(StudyAtmosphereContext)
  if (!ctx) {
    throw new Error('useAtmosphere must be used inside StudyAtmosphereProvider')
  }
  return ctx
}
