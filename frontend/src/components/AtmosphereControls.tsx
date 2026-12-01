import { useState } from 'react'
import { formatTimer, useAtmosphere } from '../lib/atmosphere'

const STUDY_PRESETS = [15, 25, 45] as const
const BREAK_PRESETS = [5, 10, 15] as const

export function AtmosphereControls() {
  const {
    musicEnabled,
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
    toggleMotionBg,
  } = useAtmosphere()

  const [editing, setEditing] = useState(false)
  const [studyDraft, setStudyDraft] = useState(String(studyMinutes))
  const [breakDraft, setBreakDraft] = useState(String(breakMinutes))

  function toggleEdit() {
    setEditing((prev) => {
      const next = !prev
      if (next) {
        setStudyDraft(String(studyMinutes))
        setBreakDraft(String(breakMinutes))
      }
      return next
    })
  }

  function applyStudyMinutes(next: number) {
    setStudyMinutes(next)
    const clamped = Math.max(1, Math.min(120, Math.round(next)))
    setStudyDraft(String(clamped))
  }

  function applyBreakMinutes(next: number) {
    setBreakMinutes(next)
    const clamped = Math.max(1, Math.min(60, Math.round(next)))
    setBreakDraft(String(clamped))
  }

  function handleStudyInput(raw: string) {
    setStudyDraft(raw)
    const parsed = Number(raw)
    if (raw.trim() !== '' && Number.isFinite(parsed) && parsed >= 1 && parsed <= 120) {
      setStudyMinutes(parsed)
    }
  }

  function handleBreakInput(raw: string) {
    setBreakDraft(raw)
    const parsed = Number(raw)
    if (raw.trim() !== '' && Number.isFinite(parsed) && parsed >= 1 && parsed <= 60) {
      setBreakMinutes(parsed)
    }
  }

  function commitStudyInput() {
    const parsed = Number(studyDraft)
    if (studyDraft.trim() === '' || !Number.isFinite(parsed)) {
      setStudyDraft(String(studyMinutes))
      return
    }
    applyStudyMinutes(parsed)
  }

  function commitBreakInput() {
    const parsed = Number(breakDraft)
    if (breakDraft.trim() === '' || !Number.isFinite(parsed)) {
      setBreakDraft(String(breakMinutes))
      return
    }
    applyBreakMinutes(parsed)
  }

  return (
    <section
      aria-label="Study atmosphere controls"
      className="space-y-2.5 rounded-xl border border-line bg-surface p-2.5 text-xs shadow-xs"
    >
      {/* Pomodoro Study / Break card */}
      <div className="space-y-2">
        <div className="flex items-center justify-between gap-1.5">
          <div className="inline-flex rounded-lg border border-line bg-surface-2 p-0.5" role="group" aria-label="Timer mode">
            <button
              type="button"
              aria-pressed={timerMode === 'study'}
              onClick={() => setTimerMode('study')}
              className={`min-h-9 rounded-md px-2.5 py-1 text-xs font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand ${
                timerMode === 'study'
                  ? 'bg-brand text-on-brand shadow-xs'
                  : 'text-slate-600 hover:text-ink'
              }`}
            >
              Study
            </button>
            <button
              type="button"
              aria-pressed={timerMode === 'break'}
              onClick={() => setTimerMode('break')}
              className={`min-h-9 rounded-md px-2.5 py-1 text-xs font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand ${
                timerMode === 'break'
                  ? 'bg-brand text-on-brand shadow-xs'
                  : 'text-slate-600 hover:text-ink'
              }`}
            >
              Break
            </button>
          </div>
          <button
            type="button"
            onClick={toggleEdit}
            aria-expanded={editing}
            aria-label="Edit timer durations"
            title="Edit timer durations"
            className={`inline-flex min-h-9 items-center gap-1 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand ${
              editing
                ? 'border-brand bg-indigo-50 text-brand'
                : 'border-line bg-surface-2 text-slate-600 hover:text-ink'
            }`}
          >
            <span aria-hidden="true">⚙</span>
            <span>Edit</span>
          </button>
        </div>

        <div className="flex items-center justify-between gap-2">
          <span
            aria-label="Pomodoro countdown"
            className="font-mono text-lg font-bold tracking-tight tabular-nums text-ink"
          >
            {formatTimer(remaining)}
          </span>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={toggleTimer}
              className={`min-h-9 rounded-lg px-3 py-1 text-xs font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand ${
                running
                  ? 'border border-line bg-surface-2 text-ink hover:border-slate-400'
                  : 'bg-brand text-on-brand hover:opacity-95'
              }`}
            >
              {running ? 'Pause' : 'Start'}
            </button>
            <button
              type="button"
              onClick={resetTimer}
              className="min-h-9 rounded-lg border border-line bg-surface-2 px-2.5 py-1 text-xs font-semibold text-slate-600 transition-colors hover:border-slate-400 hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand"
            >
              Reset
            </button>
          </div>
        </div>

        {editing && (
          <div className="space-y-2.5 rounded-lg border border-line bg-surface-2 p-2.5">
            <div className="space-y-1.5">
              <div className="flex items-center justify-between gap-2">
                <label htmlFor="atmosphere-study-mins" className="text-xs font-medium text-slate-600">
                  Study (min)
                </label>
                <input
                  id="atmosphere-study-mins"
                  type="number"
                  min={1}
                  max={120}
                  value={studyDraft}
                  onChange={(e) => handleStudyInput(e.target.value)}
                  onBlur={commitStudyInput}
                  className="min-h-9 w-16 rounded-md border border-line bg-surface px-2 py-1 text-right font-mono text-xs tabular-nums text-ink focus-visible:outline-2 focus-visible:outline-brand"
                />
              </div>
              <div className="flex flex-wrap gap-1.5">
                {STUDY_PRESETS.map((mins) => (
                  <button
                    key={mins}
                    type="button"
                    onClick={() => applyStudyMinutes(mins)}
                    className={`min-h-9 rounded-md px-2.5 py-1 text-xs font-semibold tabular-nums transition-colors focus-visible:outline-2 focus-visible:outline-brand ${
                      studyMinutes === mins
                        ? 'bg-brand text-on-brand'
                        : 'border border-line bg-surface text-slate-600 hover:text-ink'
                    }`}
                  >
                    {mins}m
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-1.5 border-t border-line pt-2">
              <div className="flex items-center justify-between gap-2">
                <label htmlFor="atmosphere-break-mins" className="text-xs font-medium text-slate-600">
                  Break (min)
                </label>
                <input
                  id="atmosphere-break-mins"
                  type="number"
                  min={1}
                  max={60}
                  value={breakDraft}
                  onChange={(e) => handleBreakInput(e.target.value)}
                  onBlur={commitBreakInput}
                  className="min-h-9 w-16 rounded-md border border-line bg-surface px-2 py-1 text-right font-mono text-xs tabular-nums text-ink focus-visible:outline-2 focus-visible:outline-brand"
                />
              </div>
              <div className="flex flex-wrap gap-1.5">
                {BREAK_PRESETS.map((mins) => (
                  <button
                    key={mins}
                    type="button"
                    onClick={() => applyBreakMinutes(mins)}
                    className={`min-h-9 rounded-md px-2.5 py-1 text-xs font-semibold tabular-nums transition-colors focus-visible:outline-2 focus-visible:outline-brand ${
                      breakMinutes === mins
                        ? 'bg-brand text-on-brand'
                        : 'border border-line bg-surface text-slate-600 hover:text-ink'
                    }`}
                  >
                    {mins}m
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Lo-fi music row */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line pt-2.5">
        <button
          type="button"
          aria-pressed={musicEnabled}
          onClick={toggleMusic}
          className={`inline-flex min-h-9 items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand ${
            musicEnabled
              ? 'bg-brand text-on-brand'
              : 'border border-line bg-surface-2 text-slate-600 hover:text-ink'
          }`}
        >
          <span aria-hidden="true">{musicEnabled ? '♫' : '♪'}</span>
          <span>{musicEnabled ? 'Lo-fi: On' : 'Lo-fi: Off'}</span>
        </button>
        {musicEnabled && (
          <label className="flex min-w-0 flex-1 items-center gap-1.5">
            <span className="sr-only">Lo-fi music volume</span>
            <input
              type="range"
              min={5}
              max={100}
              value={volume}
              onChange={(e) => setVolume(Number(e.target.value))}
              className="h-2 w-full min-w-12 cursor-pointer accent-[var(--color-brand)]"
            />
          </label>
        )}
      </div>

      {/* Ambient motion row */}
      <div className="flex items-center justify-between gap-2 border-t border-line pt-2.5">
        <button
          type="button"
          aria-pressed={motionBg}
          onClick={toggleMotionBg}
          className={`inline-flex min-h-9 w-full items-center justify-between rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand ${
            motionBg
              ? 'border border-line bg-surface-2 text-ink hover:border-slate-400'
              : 'border border-line bg-surface text-slate-500 hover:text-ink'
          }`}
        >
          <span>{motionBg ? 'Motion bg: On' : 'Motion bg: Off'}</span>
          <span
            aria-hidden="true"
            className={`inline-block size-2 rounded-full ${motionBg ? 'bg-brand' : 'bg-slate-300'}`}
          />
        </button>
      </div>
    </section>
  )
}
