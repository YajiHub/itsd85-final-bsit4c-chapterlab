import { useState } from 'react'
import {
  TEACHER_RATES,
  useTeacherAudio,
  type TeacherLectureStyle,
} from '../lib/teacherAudio'

const STYLE_LABELS: { value: TeacherLectureStyle; label: string }[] = [
  { value: 'conversational', label: 'Classroom (Full explanation)' },
  { value: 'exam_prep', label: 'Exam prep (Test traps & tips)' },
  { value: 'quick_recap', label: 'Quick recap (1 min summary)' },
]

function formatTime(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 0) return '0:00'
  const whole = Math.floor(seconds)
  const mins = Math.floor(whole / 60)
  const secs = whole % 60
  return `${mins}:${String(secs).padStart(2, '0')}`
}

function voiceOptionLabel(name: string, accent: string): string {
  if (accent.toLowerCase().includes('philippine')) return `${name} (PH)`
  return name
}

export function TeacherAudioPlayer() {
  const {
    status,
    title,
    mode,
    lectureStyle,
    script,
    voice,
    voices,
    rate,
    pausesEnabled,
    pauseRemaining,
    pausePrompt,
    currentTime,
    duration,
    chunkIndex,
    chunkCount,
    error,
    setLectureStyle,
    setPausesEnabled,
    continueFromPause,
    togglePlayPause,
    seek,
    skip,
    prevChunk,
    nextChunk,
    setVoice,
    setRate,
    close,
  } = useTeacherAudio()

  const [showTranscript, setShowTranscript] = useState(false)
  const [showOptions, setShowOptions] = useState(false)
  const [minimized, setMinimized] = useState(false)

  if (status === 'idle') return null

  const busy = status === 'scripting' || status === 'loading'
  const isPlaying = status === 'playing'
  const statusHint =
    status === 'scripting'
      ? 'Writing teacher lecture…'
      : status === 'loading'
        ? chunkCount > 1
          ? `Generating voice (part ${chunkIndex} of ${chunkCount})…`
          : 'Generating voice…'
        : status === 'error'
          ? error || 'Could not play audio.'
          : null

  function cycleRate() {
    const idx = TEACHER_RATES.indexOf(rate as (typeof TEACHER_RATES)[number])
    const next = TEACHER_RATES[(idx + 1) % TEACHER_RATES.length]
    setRate(next)
  }

  return (
    <section
      aria-label="Teacher audio player"
      className="fixed inset-x-2 bottom-[4.75rem] z-40 sm:inset-x-3 md:bottom-4 md:left-64 md:right-6"
    >
      <div className="mx-auto max-w-3xl overflow-hidden rounded-2xl border border-line bg-surface/95 text-ink shadow-2xl backdrop-blur">
        {/* Top row: mode badge, title, transcript, minimize & close */}
        <div className="flex items-center gap-1.5 border-b border-line/70 px-3 py-2 sm:gap-2 sm:px-4 sm:py-2.5">
          {minimized && (
            <button
              type="button"
              onClick={togglePlayPause}
              disabled={busy || status === 'error'}
              aria-label={busy ? 'Loading audio' : isPlaying ? 'Pause' : 'Play'}
              className="inline-flex size-8 shrink-0 items-center justify-center rounded-full bg-brand text-on-brand shadow-sm transition-colors hover:bg-brand-hover disabled:opacity-60"
            >
              {busy ? (
                <span className="size-3.5 animate-spin rounded-full border-2 border-on-brand/35 border-t-on-brand" aria-hidden="true" />
              ) : isPlaying ? (
                <svg viewBox="0 0 24 24" className="size-3.5" fill="currentColor" aria-hidden="true">
                  <rect x="6" y="5" width="4" height="14" rx="1" />
                  <rect x="14" y="5" width="4" height="14" rx="1" />
                </svg>
              ) : (
                <svg viewBox="0 0 24 24" className="size-3.5 translate-x-px" fill="currentColor" aria-hidden="true">
                  <path d="M8 5.14v13.72a1 1 0 0 0 1.52.85l11-6.86a1 1 0 0 0 0-1.7l-11-6.86A1 1 0 0 0 8 5.14Z" />
                </svg>
              )}
            </button>
          )}

          <span
            className={`hidden shrink-0 items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-semibold sm:inline-flex ${
              mode === 'lecture'
                ? 'bg-indigo-100 text-indigo-800'
                : 'bg-surface-2 text-slate-700 ring-1 ring-line'
            }`}
          >
            {mode === 'lecture' ? 'Teacher lecture' : 'Read aloud'}
          </span>

          <p className="min-w-0 flex-1 truncate text-xs font-semibold text-ink sm:text-sm" title={title}>
            {title}
          </p>

          {chunkCount > 1 && (
            <span className="inline-flex shrink-0 items-center rounded-full border border-line bg-surface-2 px-2.5 py-0.5 text-[11px] font-semibold tabular-nums text-slate-700">
              Part {chunkIndex} / {chunkCount}
            </span>
          )}

          {!minimized && script && (
            <button
              type="button"
              aria-expanded={showTranscript}
              onClick={() => {
                setShowTranscript((prev) => !prev)
                setShowOptions(false)
              }}
              className={`inline-flex min-h-8 shrink-0 items-center gap-1 rounded-lg border px-2 text-xs font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand sm:px-2.5 ${
                showTranscript
                  ? 'border-brand/50 bg-indigo-50 text-indigo-800'
                  : 'border-line bg-surface-2 text-slate-700 hover:bg-slate-100 hover:text-ink'
              }`}
            >
              Transcript
            </button>
          )}

          {!minimized && (
            <button
              type="button"
              aria-expanded={showOptions}
              aria-label="Audio voice and lecture options"
              onClick={() => {
                setShowOptions((prev) => !prev)
                setShowTranscript(false)
              }}
              className={`inline-flex min-h-8 shrink-0 items-center gap-1 rounded-lg border px-2 text-xs font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand sm:px-2.5 ${
                showOptions
                  ? 'border-brand/50 bg-indigo-50 text-indigo-800'
                  : 'border-line bg-surface-2 text-slate-700 hover:bg-slate-100 hover:text-ink'
              }`}
            >
              <span aria-hidden="true">⚙</span>
              <span className="hidden sm:inline">Voice &amp; options</span>
            </button>
          )}

          <button
            type="button"
            onClick={() => setMinimized((prev) => !prev)}
            aria-label={minimized ? 'Expand audio player' : 'Minimize audio player'}
            title={minimized ? 'Expand' : 'Minimize'}
            className="inline-flex size-8 shrink-0 items-center justify-center rounded-lg border border-line bg-surface-2 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-100 hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
          >
            {minimized ? '▲' : '▼'}
          </button>

          <button
            type="button"
            onClick={close}
            aria-label="Close audio player"
            className="inline-flex size-8 shrink-0 items-center justify-center rounded-lg border border-line bg-surface-2 text-base font-semibold leading-none text-slate-700 transition-colors hover:bg-slate-100 hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
          >
            <span aria-hidden="true">×</span>
          </button>
        </div>

        {/* Interactive recall checkpoint pause banner */}
        {status === 'checkpoint_pause' && (
          <div
            role="status"
            aria-live="polite"
            className="flex items-center justify-between gap-2 border-b border-amber-200/80 bg-amber-50 px-3 py-2 text-xs text-amber-950 sm:px-4"
          >
            <div className="flex min-w-0 items-center gap-2">
              <span
                className="size-2.5 shrink-0 animate-pulse rounded-full bg-amber-500"
                aria-hidden="true"
              />
              <span className="truncate font-medium">
                Recall checkpoint ({pauseRemaining}s) —{' '}
                {pausePrompt || 'try answering out loud!'}
              </span>
            </div>
            <button
              type="button"
              onClick={continueFromPause}
              className="shrink-0 rounded-lg border border-amber-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-amber-900 shadow-xs transition-colors hover:bg-amber-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-600"
            >
              Continue now
            </button>
          </div>
        )}

        {/* Status or error banner */}
        {statusHint && (
          <div
            role={status === 'error' ? 'alert' : 'status'}
            aria-live="polite"
            className={`flex items-center justify-between gap-2 border-b border-line/70 px-3 py-1.5 text-xs sm:px-4 ${
              status === 'error'
                ? 'bg-red-50 font-medium text-red-700'
                : 'bg-surface-2/80 text-slate-600'
            }`}
          >
            <div className="flex min-w-0 items-center gap-2">
              {busy && (
                <span
                  className="size-3 shrink-0 animate-spin rounded-full border-2 border-slate-300 border-t-brand"
                  aria-hidden="true"
                />
              )}
              <span className="truncate">{statusHint}</span>
            </div>
            {status === 'error' && script && (
              <button
                type="button"
                onClick={() => setVoice(voice)}
                className="shrink-0 rounded-md border border-red-300 bg-white px-2 py-0.5 text-[11px] font-semibold text-red-700 hover:bg-red-50"
              >
                Retry
              </button>
            )}
          </div>
        )}

        {/* Collapsible transcript reader */}
        {!minimized && showTranscript && script && (
          <div className="max-h-40 overflow-y-auto border-b border-line/70 bg-surface-2/70 px-3.5 py-2.5 sm:max-h-44 sm:px-4 sm:py-3">
            <p className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              Spoken transcript
            </p>
            <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-800">{script}</p>
          </div>
        )}

        {/* Collapsible voice & lecture options */}
        {!minimized && showOptions && (
          <div className="space-y-3 border-b border-line/70 bg-surface-2/80 px-3.5 py-3 sm:px-4">
            <div className="grid gap-2.5 sm:grid-cols-2">
              <div className="space-y-1">
                <label className="block text-[11px] font-semibold uppercase tracking-wide text-slate-500" htmlFor="teacher-voice-select">
                  Teacher voice
                </label>
                <select
                  id="teacher-voice-select"
                  aria-label="Teacher voice"
                  value={voice}
                  onChange={(e) => setVoice(e.target.value)}
                  className="min-h-9 w-full rounded-xl border border-line bg-surface px-2.5 text-xs font-medium text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
                >
                  {voices.map((v) => (
                    <option key={v.id} value={v.id} title={`${v.name} — ${v.style} (${v.accent})`}>
                      {voiceOptionLabel(v.name, v.accent)}
                    </option>
                  ))}
                </select>
              </div>

              {mode === 'lecture' && (
                <div className="space-y-1">
                  <label className="block text-[11px] font-semibold uppercase tracking-wide text-slate-500" htmlFor="teacher-lecture-style">
                    Teaching style
                  </label>
                  <select
                    id="teacher-lecture-style"
                    aria-label="Lecture style"
                    value={lectureStyle}
                    disabled={busy}
                    onChange={(e) => setLectureStyle(e.target.value as TeacherLectureStyle)}
                    className="min-h-9 w-full rounded-xl border border-line bg-surface px-2.5 text-xs font-medium text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:opacity-60"
                  >
                    {STYLE_LABELS.map((item) => (
                      <option key={item.value} value={item.value}>
                        {item.label}
                      </option>
                    ))}
                  </select>
                </div>
              )}
            </div>

            {mode === 'lecture' && (
              <div className="flex items-center justify-between gap-3 rounded-xl border border-line bg-surface px-3 py-2">
                <div className="min-w-0">
                  <p className="text-xs font-semibold text-ink">Think-aloud pauses</p>
                  <p className="text-[11px] text-slate-500">
                    Pauses 5s after quick questions so you can recall the answer before the teacher explains.
                  </p>
                </div>
                <button
                  type="button"
                  aria-pressed={pausesEnabled}
                  onClick={() => setPausesEnabled(!pausesEnabled)}
                  className={`inline-flex min-h-8 shrink-0 items-center rounded-lg border px-2.5 text-xs font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${
                    pausesEnabled
                      ? 'border-amber-300 bg-amber-50 text-amber-900 hover:bg-amber-100'
                      : 'border-line bg-surface-2 text-slate-600 hover:bg-slate-100 hover:text-ink'
                  }`}
                >
                  {pausesEnabled ? 'On' : 'Off'}
                </button>
              </div>
            )}
          </div>
        )}

        {/* Controls — clean media transport + scrubber + speed */}
        {!minimized && (
          <div className="flex flex-wrap items-center gap-2 px-3 py-2.5 sm:gap-3 sm:px-4">
            <div className="flex shrink-0 items-center gap-1 sm:gap-1.5">
              {chunkCount > 1 && (
                <button
                  type="button"
                  onClick={prevChunk}
                  disabled={busy || chunkIndex <= 1}
                  aria-label="Previous audio part"
                  title="Previous part"
                  className="inline-flex size-9 items-center justify-center rounded-xl border border-line bg-surface-2 text-ink transition-colors hover:bg-slate-100 disabled:opacity-40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
                >
                  <svg viewBox="0 0 24 24" className="size-4" fill="currentColor" aria-hidden="true">
                    <rect x="5" y="5" width="2.5" height="14" rx="1" />
                    <path d="M18.5 6.2v11.6a1 1 0 0 1-1.54.84l-8.5-5.8a1 1 0 0 1 0-1.68l8.5-5.8a1 1 0 0 1 1.54.84Z" />
                  </svg>
                </button>
              )}

              <button
                type="button"
                onClick={() => skip(-10)}
                disabled={busy || status === 'error'}
                aria-label="Rewind 10 seconds"
                className="inline-flex size-9 items-center justify-center rounded-xl border border-line bg-surface-2 text-xs font-semibold tabular-nums text-ink transition-colors hover:bg-slate-100 disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
              >
                -10s
              </button>

              <button
                type="button"
                onClick={togglePlayPause}
                disabled={busy || status === 'error'}
                aria-label={busy ? 'Loading audio' : isPlaying ? 'Pause' : 'Play'}
                className="inline-flex size-10 items-center justify-center rounded-full bg-brand text-on-brand shadow-sm transition-colors hover:bg-brand-hover disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
              >
                {busy ? (
                  <span
                    className="size-4 animate-spin rounded-full border-2 border-on-brand/35 border-t-on-brand"
                    aria-hidden="true"
                  />
                ) : isPlaying ? (
                  <svg viewBox="0 0 24 24" className="size-4.5" fill="currentColor" aria-hidden="true">
                    <rect x="6" y="5" width="4" height="14" rx="1" />
                    <rect x="14" y="5" width="4" height="14" rx="1" />
                  </svg>
                ) : (
                  <svg viewBox="0 0 24 24" className="size-4.5 translate-x-px" fill="currentColor" aria-hidden="true">
                    <path d="M8 5.14v13.72a1 1 0 0 0 1.52.85l11-6.86a1 1 0 0 0 0-1.7l-11-6.86A1 1 0 0 0 8 5.14Z" />
                  </svg>
                )}
              </button>

              <button
                type="button"
                onClick={() => skip(10)}
                disabled={busy || status === 'error'}
                aria-label="Forward 10 seconds"
                className="inline-flex size-9 items-center justify-center rounded-xl border border-line bg-surface-2 text-xs font-semibold tabular-nums text-ink transition-colors hover:bg-slate-100 disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
              >
                +10s
              </button>

              {chunkCount > 1 && (
                <button
                  type="button"
                  onClick={nextChunk}
                  disabled={busy || chunkIndex >= chunkCount}
                  aria-label="Next audio part"
                  title="Next part"
                  className="inline-flex size-9 items-center justify-center rounded-xl border border-line bg-surface-2 text-ink transition-colors hover:bg-slate-100 disabled:opacity-40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
                >
                  <svg viewBox="0 0 24 24" className="size-4" fill="currentColor" aria-hidden="true">
                    <rect x="16.5" y="5" width="2.5" height="14" rx="1" />
                    <path d="M5.5 6.2v11.6a1 1 0 0 0 1.54.84l8.5-5.8a1 1 0 0 0 0-1.68l-8.5-5.8a1 1 0 0 0-1.54.84Z" />
                  </svg>
                </button>
              )}
            </div>

            <div className="flex min-w-[9rem] flex-1 items-center gap-2">
              <input
                type="range"
                aria-label="Audio progress"
                min={0}
                max={duration > 0 ? duration : 1}
                step={0.25}
                value={duration > 0 ? Math.min(currentTime, duration) : 0}
                disabled={busy || duration <= 0}
                onChange={(e) => seek(Number(e.target.value))}
                className="h-1.5 min-w-0 flex-1 cursor-pointer accent-[var(--color-brand)] disabled:cursor-not-allowed disabled:opacity-50"
              />
              <span className="shrink-0 text-[11px] font-medium tabular-nums text-slate-600 sm:text-xs">
                {formatTime(currentTime)}/{formatTime(duration)}
              </span>
            </div>

            <button
              type="button"
              onClick={cycleRate}
              aria-label={`Playback speed ${rate}x. Click to change.`}
              className="inline-flex min-h-9 min-w-10 shrink-0 items-center justify-center rounded-xl border border-line bg-surface-2 px-2 text-xs font-semibold tabular-nums text-ink transition-colors hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
            >
              {rate}x
            </button>
          </div>
        )}
      </div>
    </section>
  )
}
