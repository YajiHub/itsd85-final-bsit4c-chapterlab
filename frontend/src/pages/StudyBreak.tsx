import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '../components/Button'
import { BlockClear } from '../components/games/BlockClear'
import { WordForge } from '../components/games/WordForge'
import { WordGuess } from '../components/games/WordGuess'
import { PageHeader } from '../components/PageHeader'
import { AmbientMusicEngine } from '../lib/ambientMusic'
import { cardClass, linkClass } from '../lib/styles'

type GameTab = 'blocks' | 'wordguess' | 'wordforge'

const TABS: { id: GameTab; label: string; blurb: string }[] = [
  { id: 'blocks', label: 'Block Clear', blurb: 'Drag or tap shapes onto the 8×8 grid to clear full rows and columns.' },
  { id: 'wordguess', label: 'Word Guess', blurb: 'Guess the hidden 5-letter study word in 6 tries.' },
  { id: 'wordforge', label: 'Word Forge', blurb: 'Swipe or tap letters around the wheel to uncover every hidden word.' },
]

const BREAK_SECONDS = 5 * 60

function formatTimer(seconds: number): string {
  const m = Math.floor(seconds / 60)
  const s = seconds % 60
  return `${m}:${String(s).padStart(2, '0')}`
}

export default function StudyBreak() {
  const [tab, setTab] = useState<GameTab>('blocks')
  const [remaining, setRemaining] = useState(BREAK_SECONDS)
  const [running, setRunning] = useState(false)
  const [musicOn, setMusicOn] = useState(false)
  const [volume, setVolume] = useState(45)
  const engineRef = useRef<AmbientMusicEngine | null>(null)

  useEffect(() => {
    const engine = new AmbientMusicEngine()
    engineRef.current = engine
    return () => {
      engine.stop()
      engineRef.current = null
    }
  }, [])

  function toggleMusic() {
    const engine = engineRef.current
    if (!engine) return
    if (musicOn) {
      engine.stop()
      setMusicOn(false)
    } else {
      engine.setVolume(volume / 100)
      engine.start()
      setMusicOn(true)
    }
  }

  function handleVolumeChange(next: number) {
    setVolume(next)
    engineRef.current?.setVolume(next / 100)
  }

  useEffect(() => {
    if (!running) return
    const timer = window.setInterval(() => {
      setRemaining((prev) => {
        if (prev <= 1) {
          setRunning(false)
          return 0
        }
        return prev - 1
      })
    }, 1000)
    return () => window.clearInterval(timer)
  }, [running])

  const activeTab = TABS.find((t) => t.id === tab) ?? TABS[0]

  return (
    <div className="space-y-6">
      <PageHeader
        title="Study break"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex flex-wrap items-center gap-2 rounded-xl border border-line bg-surface px-3 py-1.5 text-sm">
              <button
                type="button"
                aria-pressed={musicOn}
                onClick={toggleMusic}
                className={`inline-flex min-h-8 items-center gap-1.5 rounded-lg px-2.5 text-xs font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${
                  musicOn
                    ? 'bg-brand text-on-brand'
                    : 'border border-line bg-surface-2 text-ink hover:border-slate-400'
                }`}
              >
                <span aria-hidden="true">{musicOn ? '♫' : '♪'}</span>
                <span>{musicOn ? 'Lo-fi music: On' : 'Lo-fi music: Off'}</span>
              </button>
              {musicOn && (
                <label className="inline-flex items-center gap-1.5 text-xs text-slate-600">
                  <span className="sr-only">Music volume</span>
                  <input
                    type="range"
                    min={5}
                    max={100}
                    value={volume}
                    onChange={(e) => handleVolumeChange(Number(e.target.value))}
                    className="h-1.5 w-16 cursor-pointer accent-[var(--color-brand)]"
                  />
                </label>
              )}
            </div>
            <div className="flex flex-wrap items-center gap-2 rounded-xl border border-line bg-surface px-3 py-1.5 text-sm">
              <span className="font-medium text-slate-600">5-min break:</span>
              <span className="font-mono text-base font-semibold tabular-nums text-ink" role="timer">
                {formatTimer(remaining)}
              </span>
              <Button
                variant="secondary"
                className="!min-h-8 !px-2.5 text-xs"
                onClick={() => {
                  if (remaining === 0) setRemaining(BREAK_SECONDS)
                  setRunning((prev) => !prev)
                }}
              >
                {running ? 'Pause' : remaining === 0 ? 'Restart' : 'Start'}
              </Button>
              {remaining < BREAK_SECONDS && (
                <Button
                  variant="secondary"
                  className="!min-h-8 !px-2.5 text-xs"
                  onClick={() => {
                    setRunning(false)
                    setRemaining(BREAK_SECONDS)
                  }}
                >
                  Reset
                </Button>
              )}
            </div>
          </div>
        }
      />

      <p className="-mt-3 text-sm text-slate-600">
        Take a quick breather between chapters. Scores stay locally on your device.{' '}
        <Link to="/practice" className={linkClass}>
          Back to practice
        </Link>
      </p>

      {remaining === 0 && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-teal-200 bg-teal-50 px-4 py-3 text-sm text-teal-950"
        >
          <span>Break time is up — ready to jump back into your study packs?</span>
          <Link to="/practice" className="font-semibold underline underline-offset-2">
            Resume studying
          </Link>
        </div>
      )}

      <div role="tablist" aria-label="Study break games" className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1 sm:mx-0 sm:flex-wrap sm:overflow-visible sm:px-0 sm:pb-0">
        {TABS.map((item) => {
          const selected = item.id === tab
          return (
            <button
              key={item.id}
              id={`tab-${item.id}`}
              type="button"
              role="tab"
              aria-selected={selected}
              aria-controls={`panel-${item.id}`}
              onClick={() => setTab(item.id)}
              className={`min-h-11 shrink-0 rounded-full px-4 py-2 text-sm font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${
                selected
                  ? 'bg-brand text-on-brand'
                  : 'border border-line bg-surface text-ink hover:border-slate-400'
              }`}
            >
              {item.label}
            </button>
          )
        })}
      </div>

      <section
        id={`panel-${activeTab.id}`}
        role="tabpanel"
        aria-labelledby={`tab-${activeTab.id}`}
        className={`overflow-hidden p-3 sm:p-6 ${cardClass}`}
      >
        <p className="mb-3 text-sm text-slate-600 sm:mb-4">{activeTab.blurb}</p>
        {tab === 'blocks' && <BlockClear />}
        {tab === 'wordguess' && <WordGuess />}
        {tab === 'wordforge' && <WordForge />}
      </section>
    </div>
  )
}
