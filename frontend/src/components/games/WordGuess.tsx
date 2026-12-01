import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Button } from '../Button'

type LetterStatus = 'correct' | 'present' | 'absent'
type GameStatus = 'playing' | 'won' | 'lost'

interface GuessStats {
  currentStreak: number
  bestStreak: number
  played: number
  wins: number
}

const WORD_LENGTH = 5
const MAX_GUESSES = 6
const STORAGE_KEY = 'chapterlab-wordguess-stats'

const WORDS: readonly string[] = [
  'STUDY', 'NOTES', 'LOGIC', 'PROOF', 'GRAPH', 'TOPIC', 'BRAIN', 'FOCUS', 'LEARN', 'THINK',
  'INDEX', 'DRAFT', 'ESSAY', 'SOLVE', 'SKILL', 'MODEL', 'QUERY', 'STACK', 'ARRAY', 'CLASS',
  'SCOPE', 'VALUE', 'FRAME', 'TRUTH', 'AXIOM', 'CYCLE', 'STAGE', 'PHASE', 'RATIO', 'SCALE',
  'PRIME', 'SOLID', 'LIGHT', 'SOUND', 'WAVES', 'FIELD', 'FORCE', 'POWER', 'SPEED', 'ORBIT',
  'ATOMS', 'CELLS', 'GENES', 'FLORA', 'FAUNA', 'BIOME', 'EARTH', 'OCEAN', 'RIVER', 'CLOUD',
  'STORM', 'SOLAR', 'LUNAR', 'PRISM', 'LASER', 'OPTIC', 'ACIDS', 'BASES', 'BONDS', 'IONIC',
  'METER', 'LITER', 'GRAMS', 'ANGLE', 'CURVE', 'PLANE', 'POINT', 'SLOPE', 'LIMIT', 'ROOTS',
  'CHORD', 'DIGIT', 'COUNT', 'CHART', 'TABLE', 'RANGE', 'SCORE', 'GRADE', 'TESTS', 'EXAMS',
  'BOOKS', 'PAGES', 'TITLE', 'PROSE', 'VERSE', 'RHYME', 'GENRE', 'THEME', 'MOTIF', 'IRONY',
  'STYLE', 'VOICE', 'WORDS', 'NOUNS', 'VERBS', 'COMMA', 'COLON', 'QUOTE', 'CLAIM', 'IDEAS',
  'SENSE', 'HABIT', 'GOALS', 'PLANS', 'TASKS', 'STEPS', 'TIMER', 'CLOCK', 'HOURS', 'WEEKS',
  'MONTH', 'EVENT', 'EPOCH', 'CIVIC', 'STATE', 'COURT', 'TRADE', 'PRICE', 'COSTS', 'YIELD',
  'CODES', 'BYTES', 'NODES', 'TREES', 'EDGES', 'LOOPS', 'TYPES', 'INPUT', 'PARSE', 'CACHE',
]

const KEYBOARD_ROWS: readonly (readonly string[])[] = [
  ['Q', 'W', 'E', 'R', 'T', 'Y', 'U', 'I', 'O', 'P'],
  ['A', 'S', 'D', 'F', 'G', 'H', 'J', 'K', 'L'],
  ['ENTER', 'Z', 'X', 'C', 'V', 'B', 'N', 'M', 'BACK'],
]

const STATUS_PRIORITY: Record<LetterStatus, number> = {
  absent: 1,
  present: 2,
  correct: 3,
}

const DEFAULT_STATS: GuessStats = {
  currentStreak: 0,
  bestStreak: 0,
  played: 0,
  wins: 0,
}

function readStats(): GuessStats {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) return DEFAULT_STATS
    const parsed = JSON.parse(raw) as Partial<GuessStats>
    const nonNegInt = (v: unknown) => (typeof v === 'number' && Number.isFinite(v) && v >= 0 ? Math.floor(v) : 0)
    const currentStreak = nonNegInt(parsed.currentStreak)
    const bestStreak = Math.max(currentStreak, nonNegInt(parsed.bestStreak))
    const played = nonNegInt(parsed.played)
    const wins = nonNegInt(parsed.wins)
    return { currentStreak, bestStreak, played, wins }
  } catch {
    return DEFAULT_STATS
  }
}

function writeStats(stats: GuessStats) {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(stats))
  } catch {
    // Ignore storage failures in restricted browsing modes.
  }
}

function pickRandomWord(exclude?: string): string {
  if (WORDS.length <= 1) return WORDS[0] ?? 'STUDY'
  let candidate = WORDS[Math.floor(Math.random() * WORDS.length)]
  while (candidate === exclude) {
    candidate = WORDS[Math.floor(Math.random() * WORDS.length)]
  }
  return candidate
}

function evaluateGuess(guess: string, target: string): LetterStatus[] {
  const result: LetterStatus[] = Array.from({ length: WORD_LENGTH }, () => 'absent')
  const remaining: Record<string, number> = {}

  for (let i = 0; i < WORD_LENGTH; i++) {
    const t = target[i]
    if (guess[i] === t) {
      result[i] = 'correct'
    } else {
      remaining[t] = (remaining[t] ?? 0) + 1
    }
  }

  for (let i = 0; i < WORD_LENGTH; i++) {
    if (result[i] === 'correct') continue
    const g = guess[i]
    const count = remaining[g] ?? 0
    if (count > 0) {
      result[i] = 'present'
      remaining[g] = count - 1
    }
  }

  return result
}

function tileClasses(status: LetterStatus | null, hasLetter: boolean): string {
  if (status === 'correct') {
    return 'border-emerald-600 bg-emerald-600 text-white dark:border-emerald-500 dark:bg-emerald-600'
  }
  if (status === 'present') {
    return 'border-amber-600 bg-amber-600 text-white dark:border-amber-500 dark:bg-amber-600'
  }
  if (status === 'absent') {
    return 'border-slate-600 bg-slate-600 text-white dark:border-slate-300 dark:bg-slate-200 dark:text-slate-600'
  }
  if (hasLetter) {
    return 'border-slate-400 bg-surface text-ink'
  }
  return 'border-line bg-surface text-ink'
}

function keyClasses(status: LetterStatus | undefined): string {
  if (status === 'correct') {
    return 'border-emerald-600 bg-emerald-600 text-white hover:bg-emerald-700 dark:border-emerald-500 dark:bg-emerald-600 dark:hover:bg-emerald-500'
  }
  if (status === 'present') {
    return 'border-amber-600 bg-amber-600 text-white hover:bg-amber-700 dark:border-amber-500 dark:bg-amber-600 dark:hover:bg-amber-500'
  }
  if (status === 'absent') {
    return 'border-slate-600 bg-slate-600 text-white hover:bg-slate-700 dark:border-slate-300 dark:bg-slate-200 dark:text-slate-600 dark:hover:bg-slate-300'
  }
  return 'border-line bg-slate-100 text-ink hover:bg-slate-200'
}

function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false
  const tag = target.tagName
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || target.isContentEditable
}

export function WordGuess() {
  const [target, setTarget] = useState<string>(() => pickRandomWord())
  const [guesses, setGuesses] = useState<string[]>([])
  const [currentGuess, setCurrentGuess] = useState<string>('')
  const [notice, setNotice] = useState<string | null>(null)
  const [stats, setStats] = useState<GuessStats>(() => readStats())
  const [popCol, setPopCol] = useState<number | null>(null)
  const [nudgeStep, setNudgeStep] = useState<number>(0)

  const popTimerRef = useRef<number | null>(null)
  const nudgeTimersRef = useRef<number[]>([])

  const clearFeedbackTimers = useCallback(() => {
    if (popTimerRef.current !== null) {
      window.clearTimeout(popTimerRef.current)
      popTimerRef.current = null
    }
    for (const id of nudgeTimersRef.current) {
      window.clearTimeout(id)
    }
    nudgeTimersRef.current = []
  }, [])

  useEffect(() => clearFeedbackTimers, [clearFeedbackTimers])

  const triggerPop = useCallback((colIdx: number) => {
    if (popTimerRef.current !== null) {
      window.clearTimeout(popTimerRef.current)
    }
    setPopCol(colIdx)
    popTimerRef.current = window.setTimeout(() => {
      setPopCol(null)
      popTimerRef.current = null
    }, 130)
  }, [])

  const triggerNudge = useCallback(() => {
    for (const id of nudgeTimersRef.current) {
      window.clearTimeout(id)
    }
    nudgeTimersRef.current = []
    setNudgeStep(1)
    nudgeTimersRef.current.push(
      window.setTimeout(() => setNudgeStep(2), 65),
      window.setTimeout(() => setNudgeStep(3), 130),
      window.setTimeout(() => {
        setNudgeStep(0)
        nudgeTimersRef.current = []
      }, 195),
    )
  }, [])

  const evaluations = useMemo(
    () => guesses.map((guess) => evaluateGuess(guess, target)),
    [guesses, target],
  )

  const status: GameStatus = useMemo(() => {
    if (guesses.some((g) => g === target)) return 'won'
    if (guesses.length >= MAX_GUESSES) return 'lost'
    return 'playing'
  }, [guesses, target])

  const letterStatuses = useMemo(() => {
    const map: Record<string, LetterStatus> = {}
    guesses.forEach((guess, rowIdx) => {
      const rowEval = evaluations[rowIdx]
      for (let i = 0; i < WORD_LENGTH; i++) {
        const ch = guess[i]
        const nextStatus = rowEval[i]
        const prevStatus = map[ch]
        if (!prevStatus || STATUS_PRIORITY[nextStatus] > STATUS_PRIORITY[prevStatus]) {
          map[ch] = nextStatus
        }
      }
    })
    return map
  }, [guesses, evaluations])

  const startNewGame = useCallback(() => {
    clearFeedbackTimers()
    setTarget((prev) => pickRandomWord(prev))
    setGuesses([])
    setCurrentGuess('')
    setNotice(null)
    setPopCol(null)
    setNudgeStep(0)
  }, [clearFeedbackTimers])

  const submitGuess = useCallback(() => {
    if (status !== 'playing') return
    if (currentGuess.length < WORD_LENGTH) {
      setNotice(`Type ${WORD_LENGTH} letters to submit.`)
      triggerNudge()
      return
    }
    if (!/^[A-Z]{5}$/.test(currentGuess)) {
      setNotice('Use letters A–Z only.')
      triggerNudge()
      return
    }

    const nextGuesses = [...guesses, currentGuess]
    setGuesses(nextGuesses)
    setCurrentGuess('')
    setNotice(null)
    setPopCol(null)
    setNudgeStep(0)

    const won = currentGuess === target
    const lost = !won && nextGuesses.length >= MAX_GUESSES
    if (won || lost) {
      setStats((prev) => {
        const currentStreak = won ? prev.currentStreak + 1 : 0
        const next: GuessStats = {
          currentStreak,
          bestStreak: Math.max(prev.bestStreak, currentStreak),
          played: prev.played + 1,
          wins: won ? prev.wins + 1 : prev.wins,
        }
        writeStats(next)
        return next
      })
    }
  }, [currentGuess, guesses, status, target, triggerNudge])

  const handleKey = useCallback(
    (key: string) => {
      if (status !== 'playing') return
      if (key === 'ENTER') {
        submitGuess()
        return
      }
      if (key === 'BACK') {
        setCurrentGuess((prev) => prev.slice(0, -1))
        setNotice(null)
        setPopCol(null)
        return
      }
      if (/^[A-Z]$/.test(key)) {
        if (currentGuess.length < WORD_LENGTH) {
          triggerPop(currentGuess.length)
          setCurrentGuess((prev) => (prev.length < WORD_LENGTH ? prev + key : prev))
        }
        setNotice(null)
      }
    },
    [currentGuess.length, status, submitGuess, triggerPop],
  )

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if (e.ctrlKey || e.metaKey || e.altKey) return
      if (isEditableTarget(e.target)) return
      if (status !== 'playing') return

      if (e.key === 'Enter') {
        e.preventDefault()
        handleKey('ENTER')
      } else if (e.key === 'Backspace') {
        e.preventDefault()
        handleKey('BACK')
      } else if (/^[a-zA-Z]$/.test(e.key)) {
        e.preventDefault()
        handleKey(e.key.toUpperCase())
      }
    }

    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [handleKey, status])

  const winLine =
    guesses.length === 1 ? 'Solved in 1 guess!' : `Solved in ${guesses.length} guesses!`

  const nudgeClass =
    nudgeStep === 1
      ? '-translate-x-1.5'
      : nudgeStep === 2
        ? 'translate-x-1.5'
        : nudgeStep === 3
          ? '-translate-x-0.5'
          : 'translate-x-0'

  return (
    <section
      aria-label="Word Guess game"
      className="mx-auto w-full max-w-lg rounded-2xl border border-line bg-surface p-3 sm:p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-2.5 border-b border-line pb-3.5 sm:gap-3 sm:pb-4">
        <div>
          <h2 className="display-title text-xl text-ink">Word Guess</h2>
          <p className="text-xs text-slate-600">
            Guess the 5-letter study word in {MAX_GUESSES} tries.
          </p>
        </div>
        <div className="flex items-center gap-2 sm:gap-3">
          <div className="flex items-center gap-2.5 rounded-xl border border-line bg-surface-2 px-2.5 py-1.5 text-xs sm:gap-3 sm:px-3">
            <div className="text-center">
              <div className="font-bold text-ink tabular-nums">{stats.currentStreak}</div>
              <div className="text-slate-600">Streak</div>
            </div>
            <div className="h-6 w-px bg-line" aria-hidden="true" />
            <div className="text-center">
              <div className="font-bold text-ink tabular-nums">{stats.bestStreak}</div>
              <div className="text-slate-600">Best</div>
            </div>
          </div>
          <Button variant="secondary" onClick={startNewGame} className="min-h-9 px-3 py-1.5 text-xs">
            New word
          </Button>
        </div>
      </div>

      {/* 6 × 5 board */}
      <div
        role="grid"
        aria-label="Guess board"
        className="mx-auto my-4 grid w-full max-w-[17.5rem] gap-1.5 sm:my-5 sm:max-w-[18.5rem] sm:gap-2"
      >
        {Array.from({ length: MAX_GUESSES }, (_, rowIdx) => {
          const isSubmitted = rowIdx < guesses.length
          const isCurrent = rowIdx === guesses.length && status === 'playing'
          const word = isSubmitted ? guesses[rowIdx] : isCurrent ? currentGuess : ''
          const rowEval = isSubmitted ? evaluations[rowIdx] : null

          return (
            <div
              key={rowIdx}
              role="row"
              className={`grid grid-cols-5 gap-1.5 transition-transform duration-75 sm:gap-2 ${
                isCurrent ? nudgeClass : ''
              }`}
            >
              {Array.from({ length: WORD_LENGTH }, (_, colIdx) => {
                const letter = word[colIdx] ?? ''
                const cellStatus = rowEval ? rowEval[colIdx] : null
                const statusLabel = cellStatus ? `, ${cellStatus}` : ''
                const isPopped = isCurrent && popCol === colIdx

                return (
                  <div
                    key={colIdx}
                    role="gridcell"
                    aria-label={letter ? `${letter}${statusLabel}` : 'empty'}
                    style={isSubmitted ? { transitionDelay: `${colIdx * 70}ms` } : undefined}
                    className={`flex aspect-square items-center justify-center rounded-xl border-2 text-xl font-bold uppercase select-none transition-[background-color,border-color,color,transform] sm:text-2xl ${
                      isSubmitted ? 'duration-300' : 'duration-150 ease-out'
                    } ${isPopped ? 'scale-[1.08]' : 'scale-100'} ${tileClasses(cellStatus, Boolean(letter))}`}
                  >
                    {letter}
                  </div>
                )
              })}
            </div>
          )
        })}
      </div>

      {/* Inline feedback or end-of-game banner */}
      <div className="mb-3.5 min-h-11 sm:mb-4 sm:min-h-12" aria-live="polite">
        {status === 'won' && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-emerald-600/30 bg-emerald-600/10 px-4 py-2.5 text-sm">
            <span className="font-semibold text-ink">{winLine}</span>
            <Button onClick={startNewGame} className="min-h-9 px-3.5 py-1.5 text-xs">
              New word
            </Button>
          </div>
        )}
        {status === 'lost' && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface-2 px-4 py-2.5 text-sm">
            <span className="text-ink">
              Out of guesses — the word was{' '}
              <strong className="font-bold tracking-wider">{target}</strong>.
            </span>
            <Button onClick={startNewGame} className="min-h-9 px-3.5 py-1.5 text-xs">
              New word
            </Button>
          </div>
        )}
        {status === 'playing' && notice && (
          <p className="rounded-xl border border-line bg-surface-2 px-3.5 py-2 text-center text-xs font-medium text-slate-700">
            {notice}
          </p>
        )}
      </div>

      {/* On-screen QWERTY keyboard */}
      <div className="flex w-full flex-col gap-1.5" role="group" aria-label="On-screen keyboard">
        {KEYBOARD_ROWS.map((row, rowIdx) => (
          <div
            key={rowIdx}
            className={`flex w-full justify-center gap-1 sm:gap-1.5 ${
              rowIdx === 1 ? 'px-2.5 sm:px-4' : ''
            }`}
          >
            {row.map((key) => {
              const isAction = key === 'ENTER' || key === 'BACK'
              const keyStatus = isAction ? undefined : letterStatuses[key]

              return (
                <button
                  key={key}
                  type="button"
                  disabled={status !== 'playing'}
                  onClick={() => handleKey(key)}
                  aria-label={key === 'BACK' ? 'Backspace' : key === 'ENTER' ? 'Submit guess' : key}
                  className={`flex min-h-11 min-w-0 items-center justify-center rounded-lg border font-semibold select-none touch-manipulation transition-[background-color,transform] duration-100 active:translate-y-px focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:opacity-50 ${
                    isAction
                      ? 'flex-[1.5] px-1 text-[11px] tracking-wide sm:px-2 sm:text-xs'
                      : 'flex-1 px-0.5 text-xs sm:px-1.5 sm:text-base'
                  } ${keyClasses(keyStatus)}`}
                >
                  {key === 'BACK' ? (
                    <svg
                      viewBox="0 0 24 24"
                      className="h-4 w-4 shrink-0"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      aria-hidden="true"
                    >
                      <path d="M21 4H8l-7 8 7 8h13a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2z" />
                      <line x1="18" y1="9" x2="12" y2="15" />
                      <line x1="12" y1="9" x2="18" y2="15" />
                    </svg>
                  ) : (
                    key
                  )}
                </button>
              )
            })}
          </div>
        ))}
      </div>
    </section>
  )
}
