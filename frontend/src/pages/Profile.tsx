import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { setCsrfToken } from '../api/client'
import { useAuth } from '../auth'
import { Button } from '../components/Button'
import { DeleteAccountDialog } from '../components/DeleteAccountDialog'
import { PageHeader } from '../components/PageHeader'
import { ThemeToggle } from '../components/ThemeToggle'
import { useAtmosphere } from '../lib/atmosphere'
import { useMastery } from '../lib/learning'
import { cardClass, inputClass } from '../lib/styles'
import { toast } from '../lib/toast'

const STUDY_PRESETS = [15, 25, 45, 60] as const
const BREAK_PRESETS = [5, 10, 15] as const

export default function Profile() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const isStudent = user?.role === 'student'
  const { data: mastery, isLoading: masteryLoading } = useMastery(isStudent)
  const {
    musicEnabled,
    toggleMusic,
    volume,
    setVolume,
    studyMinutes,
    setStudyMinutes,
    breakMinutes,
    setBreakMinutes,
    motionBg,
    toggleMotionBg,
  } = useAtmosphere()

  const [studyDraft, setStudyDraft] = useState<string | null>(null)
  const [breakDraft, setBreakDraft] = useState<string | null>(null)
  const [deleteOpen, setDeleteOpen] = useState(false)

  const studyValue = studyDraft ?? String(studyMinutes)
  const breakValue = breakDraft ?? String(breakMinutes)

  function handleStudyInput(raw: string) {
    setStudyDraft(raw)
    const parsed = Number(raw)
    if (raw.trim() !== '' && Number.isFinite(parsed) && parsed >= 1 && parsed <= 120) {
      setStudyMinutes(parsed)
    }
  }

  function commitStudyInput() {
    if (studyDraft === null) return
    const parsed = Number(studyDraft)
    if (studyDraft.trim() !== '' && Number.isFinite(parsed)) {
      setStudyMinutes(parsed)
    }
    setStudyDraft(null)
  }

  function handleBreakInput(raw: string) {
    setBreakDraft(raw)
    const parsed = Number(raw)
    if (raw.trim() !== '' && Number.isFinite(parsed) && parsed >= 1 && parsed <= 60) {
      setBreakMinutes(parsed)
    }
  }

  function commitBreakInput() {
    if (breakDraft === null) return
    const parsed = Number(breakDraft)
    if (breakDraft.trim() !== '' && Number.isFinite(parsed)) {
      setBreakMinutes(parsed)
    }
    setBreakDraft(null)
  }

  function handleAccountDeleted() {
    setDeleteOpen(false)
    setCsrfToken(null)
    queryClient.clear()
    queryClient.setQueryData(['auth', 'me'], null)
    toast({ tone: 'info', title: 'Account deleted' })
    navigate('/signin', { replace: true })
  }

  const totalLessons = mastery ? mastery.lessons.length.toLocaleString() : masteryLoading ? '…' : '0'
  const accuracyLabel = mastery
    ? mastery.overallAccuracyPct !== null
      ? `${Math.round(mastery.overallAccuracyPct)}%`
      : '—'
    : masteryLoading
      ? '…'
      : '—'
  const totalAnswered = mastery ? mastery.totalAnswered.toLocaleString() : masteryLoading ? '…' : '0'

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader title="Profile & account" />

      {/* Account card */}
      <section aria-labelledby="profile-account-heading" className={`${cardClass} p-5 sm:p-6`}>
        <h2 id="profile-account-heading" className="eyebrow text-slate-500">
          Account
        </h2>
        <div className="mt-4 flex flex-wrap items-center gap-4">
          <span
            aria-hidden="true"
            className="grid size-14 shrink-0 place-items-center rounded-full bg-indigo-100 text-xl font-bold uppercase text-indigo-700"
          >
            {user?.email.charAt(0) ?? 'S'}
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-lg font-semibold text-ink" title={user?.email}>
              {user?.email}
            </p>
            <p className="text-sm capitalize text-slate-600">{user?.role ?? 'student'}</p>
          </div>
        </div>

        {isStudent && (
        <dl className="mt-5 grid grid-cols-3 gap-3 border-t border-line pt-5">
          <div className="rounded-xl border border-line bg-surface-2 px-3.5 py-3">
            <dt className="text-xs font-medium text-slate-500">Total lessons</dt>
            <dd className="mt-1 text-xl font-bold tabular-nums text-ink">{totalLessons}</dd>
          </div>
          <div className="rounded-xl border border-line bg-surface-2 px-3.5 py-3">
            <dt className="text-xs font-medium text-slate-500">Overall accuracy</dt>
            <dd className="mt-1 text-xl font-bold tabular-nums text-ink">{accuracyLabel}</dd>
          </div>
          <div className="rounded-xl border border-line bg-surface-2 px-3.5 py-3">
            <dt className="text-xs font-medium text-slate-500">Total answered</dt>
            <dd className="mt-1 text-xl font-bold tabular-nums text-ink">{totalAnswered}</dd>
          </div>
        </dl>
        )}
      </section>

      {/* Study atmosphere & preferences card */}
      <section aria-labelledby="profile-preferences-heading" className={`${cardClass} space-y-6 p-5 sm:p-6`}>
        <div>
          <h2 id="profile-preferences-heading" className="text-lg font-semibold text-ink">
            Study atmosphere &amp; preferences
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Customize your study environment, ambient audio, and Pomodoro intervals.
          </p>
        </div>

        {/* Theme */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-5">
          <div>
            <p className="text-sm font-semibold text-ink">Color theme</p>
            <p className="text-xs text-slate-500">Switch between light paper and dark night-library mode.</p>
          </div>
          <ThemeToggle className="size-11" />
        </div>

        {/* Lo-fi music */}
        <div className="space-y-3 border-t border-line pt-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-sm font-semibold text-ink">Lo-fi background music</p>
              <p className="text-xs text-slate-500">Gentle procedural lo-fi synth while you study.</p>
            </div>
            <button
              type="button"
              aria-pressed={musicEnabled}
              onClick={toggleMusic}
              className={`inline-flex min-h-11 items-center gap-2 rounded-lg px-4 text-sm font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${
                musicEnabled
                  ? 'bg-brand text-on-brand'
                  : 'border border-line bg-surface-2 text-ink hover:border-slate-400'
              }`}
            >
              <span aria-hidden="true">{musicEnabled ? '♫' : '♪'}</span>
              <span>{musicEnabled ? 'Music: On' : 'Music: Off'}</span>
            </button>
          </div>

          <label className="block space-y-1.5">
            <div className="flex items-center justify-between text-xs font-medium text-slate-600">
              <span>Music volume</span>
              <span className="font-mono tabular-nums">{volume}%</span>
            </div>
            <input
              type="range"
              min={5}
              max={100}
              value={volume}
              onChange={(e) => setVolume(Number(e.target.value))}
              aria-label="Lo-fi music volume"
              className="h-2 w-full cursor-pointer accent-[var(--color-brand)]"
            />
          </label>
        </div>

        {/* Pomodoro durations */}
        <div className="grid gap-5 border-t border-line pt-5 sm:grid-cols-2">
          <div className="space-y-2.5">
            <label htmlFor="profile-study-mins" className="block text-sm font-semibold text-ink">
              Pomodoro study (minutes)
            </label>
            <input
              id="profile-study-mins"
              type="number"
              min={1}
              max={120}
              value={studyValue}
              onChange={(e) => handleStudyInput(e.target.value)}
              onBlur={commitStudyInput}
              className={`${inputClass} font-mono tabular-nums`}
            />
            <div className="flex flex-wrap gap-2">
              {STUDY_PRESETS.map((mins) => (
                <button
                  key={mins}
                  type="button"
                  onClick={() => {
                    setStudyMinutes(mins)
                    setStudyDraft(null)
                  }}
                  className={`min-h-11 rounded-lg px-3.5 text-sm font-semibold tabular-nums transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${
                    studyMinutes === mins
                      ? 'bg-brand text-on-brand'
                      : 'border border-line bg-surface-2 text-slate-700 hover:border-slate-400 hover:text-ink'
                  }`}
                >
                  {mins}m
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-2.5">
            <label htmlFor="profile-break-mins" className="block text-sm font-semibold text-ink">
              Pomodoro break (minutes)
            </label>
            <input
              id="profile-break-mins"
              type="number"
              min={1}
              max={60}
              value={breakValue}
              onChange={(e) => handleBreakInput(e.target.value)}
              onBlur={commitBreakInput}
              className={`${inputClass} font-mono tabular-nums`}
            />
            <div className="flex flex-wrap gap-2">
              {BREAK_PRESETS.map((mins) => (
                <button
                  key={mins}
                  type="button"
                  onClick={() => {
                    setBreakMinutes(mins)
                    setBreakDraft(null)
                  }}
                  className={`min-h-11 rounded-lg px-3.5 text-sm font-semibold tabular-nums transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${
                    breakMinutes === mins
                      ? 'bg-brand text-on-brand'
                      : 'border border-line bg-surface-2 text-slate-700 hover:border-slate-400 hover:text-ink'
                  }`}
                >
                  {mins}m
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Moving ambient background */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-5">
          <div>
            <p className="text-sm font-semibold text-ink">Moving ambient background</p>
            <p className="text-xs text-slate-500">Subtle animated light gradients behind study pages.</p>
          </div>
          <button
            type="button"
            aria-pressed={motionBg}
            onClick={toggleMotionBg}
            className={`inline-flex min-h-11 items-center gap-2.5 rounded-lg px-4 text-sm font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${
              motionBg
                ? 'bg-brand text-on-brand'
                : 'border border-line bg-surface-2 text-ink hover:border-slate-400'
            }`}
          >
            <span>{motionBg ? 'Ambient motion: On' : 'Ambient motion: Off'}</span>
            <span
              aria-hidden="true"
              className={`inline-block size-2.5 rounded-full ${motionBg ? 'bg-on-brand' : 'bg-slate-400'}`}
            />
          </button>
        </div>
      </section>

      {/* Danger zone card (students only — admins cannot self-delete) */}
      {isStudent && (
        <>
          <section
            aria-labelledby="profile-danger-heading"
            className="rounded-2xl border border-red-200 bg-red-50/40 p-5 dark:border-red-900/50 dark:bg-red-950/20 sm:p-6"
          >
            <h2 id="profile-danger-heading" className="text-lg font-semibold text-red-800 dark:text-red-700">
              Delete account
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-700">
              Permanently delete your account and all associated data. All of your lessons, uploaded materials, study packs,
              exam history, and review cards will be permanently deleted and cannot be recovered.
            </p>
            <div className="mt-4">
              <Button variant="danger" onClick={() => setDeleteOpen(true)}>
                Delete account
              </Button>
            </div>
          </section>

          <DeleteAccountDialog
            open={deleteOpen}
            email={user?.email}
            onClose={() => setDeleteOpen(false)}
            onDeleted={handleAccountDeleted}
          />
        </>
      )}
    </div>
  )
}
