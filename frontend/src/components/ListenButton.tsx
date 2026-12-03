import type { MouseEvent } from 'react'
import { useTeacherAudio, type TeacherLectureStyle } from '../lib/teacherAudio'

function SpeakerIcon({ className = 'size-4' }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.9"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
      className={`shrink-0 ${className}`}
    >
      <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
      <path d="M15.54 8.46a5 5 0 0 1 0 7.07" />
      <path d="M19.07 4.93a10 10 0 0 1 0 14.14" />
    </svg>
  )
}

function HeadphonesIcon({ className = 'size-4' }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.9"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
      className={`shrink-0 ${className}`}
    >
      <path d="M3 18v-6a9 9 0 0 1 18 0v6" />
      <path d="M21 19a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3Z" />
      <path d="M3 19a2 2 0 0 0 2 2h1a2 2 0 0 0 2-2v-3a2 2 0 0 0-2-2H3Z" />
    </svg>
  )
}

export function ListenButton({
  title,
  text,
  lessonId,
  materialId,
  packId,
  progressKey,
  label = 'Listen',
  compact = false,
  className = '',
  ariaLabel,
}: {
  title: string
  text?: string
  lessonId?: string
  materialId?: string
  packId?: string
  progressKey?: string
  label?: string
  compact?: boolean
  className?: string
  ariaLabel?: string
}) {
  const { speakText, speakSource } = useTeacherAudio()
  const hasSource = Boolean(packId || (lessonId && materialId))
  const disabled = !text?.trim() && !hasSource

  function handleClick(event: MouseEvent<HTMLButtonElement>) {
    event.stopPropagation()
    if (disabled) return
    if (hasSource) {
      void speakSource({ title, text, lessonId, materialId, packId, progressKey })
    } else if (text) {
      void speakText({ title, text, progressKey })
    }
  }

  return (
    <button
      type="button"
      onClick={handleClick}
      disabled={disabled}
      aria-label={ariaLabel ?? `${label}: ${title}`}
      className={`inline-flex items-center justify-center gap-1.5 rounded-lg border border-line bg-surface-2 font-semibold text-ink transition-colors hover:border-brand/50 hover:bg-indigo-50 hover:text-indigo-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:cursor-not-allowed disabled:opacity-50 ${
        compact ? 'min-h-9 px-2.5 text-xs' : 'min-h-10 px-3.5 text-sm'
      } ${className}`.trim()}
    >
      <SpeakerIcon className={compact ? 'size-3.5' : 'size-4'} />
      <span>{label}</span>
    </button>
  )
}

export function TeacherLectureButton({
  title,
  lessonId,
  materialId,
  sectionIndex,
  packId,
  text,
  style,
  progressKey,
  label = 'Teacher lecture',
  compact = false,
  className = '',
  ariaLabel,
}: {
  title: string
  lessonId?: string
  materialId?: string
  sectionIndex?: number
  packId?: string
  text?: string
  style?: TeacherLectureStyle
  progressKey?: string
  label?: string
  compact?: boolean
  className?: string
  ariaLabel?: string
}) {
  const { playLecture } = useTeacherAudio()

  function handleClick(event: MouseEvent<HTMLButtonElement>) {
    event.stopPropagation()
    void playLecture({ title, lessonId, materialId, sectionIndex, packId, text, style, progressKey })
  }

  return (
    <button
      type="button"
      onClick={handleClick}
      aria-label={ariaLabel ?? `${label}: ${title}`}
      className={`inline-flex items-center justify-center gap-1.5 rounded-lg border border-brand/35 bg-indigo-50 font-semibold text-indigo-800 transition-colors hover:border-brand hover:bg-indigo-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:cursor-not-allowed disabled:opacity-50 ${
        compact ? 'min-h-9 px-2.5 text-xs' : 'min-h-10 px-3.5 text-sm'
      } ${className}`.trim()}
    >
      <HeadphonesIcon className={compact ? 'size-3.5' : 'size-4'} />
      <span>{label}</span>
    </button>
  )
}
