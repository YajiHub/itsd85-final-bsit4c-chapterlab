import { type PointerEvent, useCallback, useEffect, useRef, useState } from 'react'
import { Button } from '../Button'

type Puzzle = {
  id: string
  letters: string
  words: string[]
}

type Feedback = {
  tone: 'success' | 'info' | 'error'
  message: string
}

type Point = {
  x: number
  y: number
}

type NodePosition = Point & {
  leftPct: number
  topPct: number
}

type DragSession = {
  pointerId: number
  startIndex: number
  startPoint: Point
  baseSelection: number[]
  chain: number[]
  dragged: boolean
}

const STORAGE_KEY = 'chapterlab-wordforge-solved'
const WHEEL_SIZE = 240
const WHEEL_CENTER = WHEEL_SIZE / 2
const WHEEL_RADIUS = 84
const NODE_HIT_RADIUS = 28
const DRAG_START_DISTANCE = 10

const NODE_POSITIONS: NodePosition[] = Array.from({ length: 6 }, (_, i) => {
  const angleRad = ((i * 60 - 90) * Math.PI) / 180
  const x = WHEEL_CENTER + WHEEL_RADIUS * Math.cos(angleRad)
  const y = WHEEL_CENTER + WHEEL_RADIUS * Math.sin(angleRad)
  return {
    x,
    y,
    leftPct: (x / WHEEL_SIZE) * 100,
    topPct: (y / WHEEL_SIZE) * 100,
  }
})

function findNodeAtPoint(point: Point): number | null {
  let closestIdx: number | null = null
  let closestDistSq = NODE_HIT_RADIUS * NODE_HIT_RADIUS
  for (let i = 0; i < NODE_POSITIONS.length; i += 1) {
    const dx = point.x - NODE_POSITIONS[i].x
    const dy = point.y - NODE_POSITIONS[i].y
    const distSq = dx * dx + dy * dy
    if (distSq <= closestDistSq) {
      closestDistSq = distSq
      closestIdx = i
    }
  }
  return closestIdx
}

const PUZZLES: Puzzle[] = [
  {
    id: 'planet',
    letters: 'PLANET',
    words: ['ANT', 'PAN', 'TAP', 'LATE', 'NEAT', 'PLAN', 'PLANE', 'PLANT', 'PLANET'],
  },
  {
    id: 'garden',
    letters: 'GARDEN',
    words: ['AGE', 'DEN', 'RED', 'DARE', 'DEAR', 'NEAR', 'READ', 'GRADE', 'GRAND', 'GARDEN'],
  },
  {
    id: 'stream',
    letters: 'STREAM',
    words: ['ART', 'EAR', 'SEA', 'RATE', 'STAR', 'TEAM', 'SMART', 'STEAM', 'MASTER', 'STREAM'],
  },
  {
    id: 'bright',
    letters: 'BRIGHT',
    words: ['BIG', 'BIT', 'HIT', 'RIG', 'GRIT', 'BIRTH', 'GIRTH', 'RIGHT', 'BRIGHT'],
  },
  {
    id: 'create',
    letters: 'CREATE',
    words: ['ACT', 'ART', 'CAR', 'CAT', 'CARE', 'RACE', 'TREE', 'REACT', 'TRACE', 'CREATE'],
  },
  {
    id: 'nature',
    letters: 'NATURE',
    words: ['ANT', 'ART', 'RUN', 'TEN', 'NEAR', 'RATE', 'RENT', 'TRUE', 'TUNE', 'NATURE'],
  },
  {
    id: 'silver',
    letters: 'SILVER',
    words: ['LIE', 'SIR', 'ISLE', 'LIVE', 'RISE', 'VEIL', 'LIVER', 'LIVES', 'SILVER'],
  },
  {
    id: 'change',
    letters: 'CHANGE',
    words: ['ACE', 'AGE', 'CAN', 'HEN', 'ACHE', 'CAGE', 'CANE', 'EACH', 'HANG', 'CHANGE'],
  },
  {
    id: 'simple',
    letters: 'SIMPLE',
    words: ['LIP', 'PIE', 'SIP', 'LIME', 'MILE', 'PILE', 'SLIM', 'SLIP', 'SMILE', 'SIMPLE'],
  },
  {
    id: 'reason',
    letters: 'REASON',
    words: ['EAR', 'ONE', 'SEA', 'SON', 'EARN', 'NEAR', 'NOSE', 'ROSE', 'SNORE', 'REASON'],
  },
  {
    id: 'design',
    letters: 'DESIGN',
    words: ['DEN', 'DIG', 'END', 'DINE', 'SEND', 'SIDE', 'SIGN', 'SING', 'DESIGN', 'SIGNED'],
  },
  {
    id: 'memory',
    letters: 'MEMORY',
    words: ['MOM', 'ORE', 'ROE', 'RYE', 'MEMO', 'MORE', 'YORE', 'MEMORY'],
  },
  {
    id: 'method',
    letters: 'METHOD',
    words: ['DOT', 'HOT', 'MET', 'THE', 'DOME', 'HOME', 'MODE', 'MOTH', 'THEM', 'METHOD'],
  },
  {
    id: 'theory',
    letters: 'THEORY',
    words: ['HER', 'HOT', 'THE', 'TOY', 'TRY', 'HERO', 'THEY', 'TORE', 'OTHER', 'THEORY'],
  },
  {
    id: 'source',
    letters: 'SOURCE',
    words: ['OUR', 'CORE', 'CURE', 'ROSE', 'SOUR', 'SURE', 'USER', 'SCORE', 'COURSE', 'SOURCE'],
  },
  {
    id: 'winter',
    letters: 'WINTER',
    words: ['NET', 'NEW', 'TEN', 'WIN', 'RENT', 'TWIN', 'WENT', 'WINE', 'WRITE', 'WINTER'],
  },
]

function shuffleLetters(letters: string[]): string[] {
  const next = [...letters]
  for (let i = next.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[next[i], next[j]] = [next[j], next[i]]
  }
  if (next.join('') === letters.join('') && next.length > 1) {
    ;[next[0], next[1]] = [next[1], next[0]]
  }
  return next
}

function readSolvedCount(): number {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    const parsed = raw ? Number.parseInt(raw, 10) : 0
    return Number.isFinite(parsed) && parsed > 0 ? parsed : 0
  } catch {
    return 0
  }
}

function writeSolvedCount(count: number) {
  try {
    window.localStorage.setItem(STORAGE_KEY, String(count))
  } catch {
    // Ignore storage errors in restricted browsing contexts.
  }
}

function feedbackClasses(tone: Feedback['tone']): string {
  if (tone === 'success') {
    return 'border-teal-200 bg-teal-50 text-teal-900 dark:border-teal-300/40 dark:bg-teal-50 dark:text-teal-900'
  }
  if (tone === 'error') {
    return 'border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-300/40 dark:bg-rose-50 dark:text-rose-800'
  }
  return 'border-amber-200 bg-amber-50 text-amber-900 dark:border-amber-100 dark:bg-amber-50 dark:text-amber-900'
}

export function WordForge() {
  const [puzzleIndex, setPuzzleIndex] = useState(0)
  const puzzle = PUZZLES[puzzleIndex]

  const [tiles, setTiles] = useState<string[]>(() => shuffleLetters(puzzle.letters.split('')))
  const [selectedIndices, setSelectedIndices] = useState<number[]>([])
  const [foundWords, setFoundWords] = useState<string[]>([])
  const [hintedWords, setHintedWords] = useState<string[]>([])
  const [feedback, setFeedback] = useState<Feedback | null>(null)
  const [solvedCount, setSolvedCount] = useState<number>(() => readSolvedCount())
  const [countedCurrentPuzzle, setCountedCurrentPuzzle] = useState(false)
  const [pointerPos, setPointerPos] = useState<Point | null>(null)
  const [showRubberBand, setShowRubberBand] = useState(false)

  const wheelRef = useRef<HTMLDivElement | null>(null)
  const dragRef = useRef<DragSession | null>(null)

  const sortedTargets = [...puzzle.words].sort(
    (a, b) => a.length - b.length || a.localeCompare(b),
  )
  const isComplete = foundWords.length === puzzle.words.length
  const currentGuess = selectedIndices.map((idx) => tiles[idx]).join('')
  const progressPct = Math.round((foundWords.length / puzzle.words.length) * 100)

  const getWheelPoint = useCallback((clientX: number, clientY: number): Point | null => {
    const wheel = wheelRef.current
    if (!wheel) return null
    const rect = wheel.getBoundingClientRect()
    if (rect.width === 0 || rect.height === 0) return null
    return {
      x: ((clientX - rect.left) / rect.width) * WHEEL_SIZE,
      y: ((clientY - rect.top) / rect.height) * WHEEL_SIZE,
    }
  }, [])

  const recordFoundWord = useCallback(
    (word: string, message: string) => {
      const nextFound = [...foundWords, word]
      setFoundWords(nextFound)
      setSelectedIndices([])
      if (nextFound.length === puzzle.words.length) {
        setFeedback({ tone: 'success', message: `All words forged! ${message}` })
        if (!countedCurrentPuzzle) {
          setCountedCurrentPuzzle(true)
          setSolvedCount((prev) => {
            const updated = prev + 1
            writeSolvedCount(updated)
            return updated
          })
        }
      } else {
        setFeedback({ tone: 'success', message })
      }
    },
    [countedCurrentPuzzle, foundWords, puzzle.words.length],
  )

  const handleTileClick = useCallback(
    (index: number) => {
      if (isComplete || selectedIndices.includes(index)) return
      setSelectedIndices((prev) => [...prev, index])
      setFeedback(null)
    },
    [isComplete, selectedIndices],
  )

  const handleBackspace = useCallback(() => {
    setSelectedIndices((prev) => prev.slice(0, -1))
  }, [])

  const handleClear = useCallback(() => {
    setSelectedIndices([])
  }, [])

  const handleShuffle = useCallback(() => {
    dragRef.current = null
    setPointerPos(null)
    setShowRubberBand(false)
    setTiles((prev) => shuffleLetters(prev))
    setSelectedIndices([])
  }, [])

  const submitWord = useCallback(
    (word: string, clearOnTooShort: boolean) => {
      if (isComplete || word.length === 0) return
      if (word.length < 3) {
        setFeedback({ tone: 'info', message: 'Words must be at least 3 letters.' })
        if (clearOnTooShort) {
          setSelectedIndices([])
        }
        return
      }
      if (foundWords.includes(word)) {
        setFeedback({ tone: 'info', message: `Already found ${word}` })
        setSelectedIndices([])
        return
      }
      if (!puzzle.words.includes(word)) {
        setFeedback({ tone: 'error', message: `"${word}" is not in this puzzle` })
        setSelectedIndices([])
        return
      }
      recordFoundWord(word, `Nice! Found ${word}`)
    },
    [foundWords, isComplete, puzzle.words, recordFoundWord],
  )

  const handleSubmit = useCallback(() => {
    submitWord(currentGuess, false)
  }, [currentGuess, submitWord])

  const handleWheelPointerDown = useCallback(
    (event: PointerEvent<HTMLDivElement>) => {
      if (isComplete) return
      if (event.pointerType === 'mouse' && event.button !== 0) return
      const target = event.target as HTMLElement | null
      if (target?.closest('[data-wheel-shuffle]')) return

      const point = getWheelPoint(event.clientX, event.clientY)
      if (!point) return

      const buttonEl = target?.closest<HTMLElement>('[data-letter-index]')
      const attrIndex = buttonEl ? Number.parseInt(buttonEl.dataset.letterIndex ?? '', 10) : Number.NaN
      const startIndex = Number.isInteger(attrIndex) ? attrIndex : findNodeAtPoint(point)
      if (startIndex === null) return

      event.preventDefault()
      try {
        event.currentTarget.setPointerCapture(event.pointerId)
      } catch {
        // Ignore capture failures on synthetic/unsupported pointer events.
      }

      const baseSelection = selectedIndices
      dragRef.current = {
        pointerId: event.pointerId,
        startIndex,
        startPoint: point,
        baseSelection,
        chain: [startIndex],
        dragged: false,
      }
      setPointerPos(point)
      setFeedback(null)

      if (baseSelection.length === 0) {
        setSelectedIndices([startIndex])
        setShowRubberBand(true)
      } else {
        setShowRubberBand(false)
      }
    },
    [getWheelPoint, isComplete, selectedIndices],
  )

  const handleWheelPointerMove = useCallback(
    (event: PointerEvent<HTMLDivElement>) => {
      const drag = dragRef.current
      if (!drag || drag.pointerId !== event.pointerId) return

      const point = getWheelPoint(event.clientX, event.clientY)
      if (!point) return
      setPointerPos(point)

      const dx = point.x - drag.startPoint.x
      const dy = point.y - drag.startPoint.y
      const movedFar = dx * dx + dy * dy >= DRAG_START_DISTANCE * DRAG_START_DISTANCE

      const hitIndex = findNodeAtPoint(point)

      if (!drag.dragged && (movedFar || (hitIndex !== null && hitIndex !== drag.startIndex))) {
        drag.dragged = true
        setShowRubberBand(true)
        setSelectedIndices([...drag.chain])
      }

      if (hitIndex === null) return

      const chain = drag.chain
      if (chain.length >= 2 && chain[chain.length - 2] === hitIndex) {
        chain.pop()
        setSelectedIndices([...chain])
        return
      }

      if (!chain.includes(hitIndex)) {
        drag.dragged = true
        chain.push(hitIndex)
        setShowRubberBand(true)
        setSelectedIndices([...chain])
      }
    },
    [getWheelPoint],
  )

  const finishDrag = useCallback(
    (event: PointerEvent<HTMLDivElement>, cancelled: boolean) => {
      const drag = dragRef.current
      if (!drag || drag.pointerId !== event.pointerId) return

      dragRef.current = null
      setPointerPos(null)
      setShowRubberBand(false)

      try {
        if (event.currentTarget.hasPointerCapture(event.pointerId)) {
          event.currentTarget.releasePointerCapture(event.pointerId)
        }
      } catch {
        // Ignore release failures.
      }

      if (cancelled) {
        setSelectedIndices(drag.dragged ? [] : drag.baseSelection)
        return
      }

      if (drag.dragged) {
        if (drag.chain.length >= 2) {
          const word = drag.chain.map((idx) => tiles[idx]).join('')
          submitWord(word, true)
        } else {
          setSelectedIndices([])
        }
        return
      }

      // Single tap on a letter node: append to the current guess without auto-submitting.
      if (!drag.baseSelection.includes(drag.startIndex)) {
        setSelectedIndices([...drag.baseSelection, drag.startIndex])
      }
    },
    [submitWord, tiles],
  )

  const handleWheelPointerUp = useCallback(
    (event: PointerEvent<HTMLDivElement>) => {
      finishDrag(event, false)
    },
    [finishDrag],
  )

  const handleWheelPointerCancel = useCallback(
    (event: PointerEvent<HTMLDivElement>) => {
      finishDrag(event, true)
    },
    [finishDrag],
  )

  const handleHint = useCallback(() => {
    if (isComplete) return
    const unfound = sortedTargets.filter((word) => !foundWords.includes(word))
    if (unfound.length === 0) return

    const unhinted = unfound.find((word) => !hintedWords.includes(word))
    if (unhinted) {
      setHintedWords((prev) => [...prev, unhinted])
      setFeedback({
        tone: 'info',
        message: `Hint: a ${unhinted.length}-letter word starts with "${unhinted[0]}".`,
      })
      return
    }

    const revealWord = unfound[0]
    recordFoundWord(revealWord, `Hint revealed ${revealWord}`)
  }, [foundWords, hintedWords, isComplete, recordFoundWord, sortedTargets])

  const loadPuzzle = useCallback((nextIndex: number) => {
    const normalized = ((nextIndex % PUZZLES.length) + PUZZLES.length) % PUZZLES.length
    const nextPuzzle = PUZZLES[normalized]
    dragRef.current = null
    setPointerPos(null)
    setShowRubberBand(false)
    setPuzzleIndex(normalized)
    setTiles(shuffleLetters(nextPuzzle.letters.split('')))
    setSelectedIndices([])
    setFoundWords([])
    setHintedWords([])
    setFeedback(null)
    setCountedCurrentPuzzle(false)
  }, [])

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.metaKey || event.ctrlKey || event.altKey) return
      const target = event.target as HTMLElement | null
      if (
        target &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.tagName === 'SELECT' ||
          target.isContentEditable)
      ) {
        return
      }

      if (event.key === 'Backspace') {
        if (selectedIndices.length > 0) {
          event.preventDefault()
          handleBackspace()
        }
        return
      }

      if (event.key === 'Escape') {
        if (selectedIndices.length > 0) {
          event.preventDefault()
          handleClear()
        }
        return
      }

      if (event.key === 'Enter') {
        if (selectedIndices.length > 0) {
          event.preventDefault()
          handleSubmit()
        }
        return
      }

      if (/^[a-zA-Z]$/.test(event.key) && !isComplete) {
        const letter = event.key.toUpperCase()
        const matchIndex = tiles.findIndex(
          (tile, idx) => tile === letter && !selectedIndices.includes(idx),
        )
        if (matchIndex !== -1) {
          event.preventDefault()
          handleTileClick(matchIndex)
        }
      }
    }

    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [
    handleBackspace,
    handleClear,
    handleSubmit,
    handleTileClick,
    isComplete,
    selectedIndices,
    tiles,
  ])

  const polylinePoints = (() => {
    if (selectedIndices.length === 0) return ''
    const pts = selectedIndices.map((idx) => {
      const pos = NODE_POSITIONS[idx]
      return `${pos.x.toFixed(1)},${pos.y.toFixed(1)}`
    })
    if (showRubberBand && pointerPos) {
      pts.push(`${pointerPos.x.toFixed(1)},${pointerPos.y.toFixed(1)}`)
    }
    return pts.length >= 2 ? pts.join(' ') : ''
  })()

  return (
    <section
      aria-label="Word Forge puzzle"
      className="mx-auto w-full max-w-2xl rounded-2xl border border-line bg-surface p-4 shadow-sm sm:p-6"
    >
      {/* Header & progress */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="eyebrow text-brand">Word Forge</p>
          <h2 className="display-title mt-0.5 text-2xl text-ink">
            Puzzle {puzzleIndex + 1} of {PUZZLES.length}
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Found <span className="font-semibold text-ink">{foundWords.length}</span> of{' '}
            <span className="font-semibold text-ink">{puzzle.words.length}</span> words
          </p>
        </div>

        <div className="flex items-center gap-2">
          <span className="inline-flex items-center rounded-full border border-line bg-surface-2 px-3 py-1 text-xs font-semibold text-slate-700">
            Solved: {solvedCount}
          </span>
          <Button
            variant="ghost"
            onClick={() => loadPuzzle(puzzleIndex + 1)}
            className="min-h-9 px-3 py-1.5 text-xs"
          >
            Skip
          </Button>
        </div>
      </div>

      {/* Progress bar */}
      <div
        role="progressbar"
        aria-valuenow={foundWords.length}
        aria-valuemin={0}
        aria-valuemax={puzzle.words.length}
        aria-label="Words found"
        className="mt-4 h-2 w-full overflow-hidden rounded-full bg-slate-100"
      >
        <div
          className="h-full rounded-full bg-brand transition-[width] duration-300"
          style={{ width: `${progressPct}%` }}
        />
      </div>

      {/* Target word slots */}
      <div className="mt-4 grid grid-cols-2 gap-2 sm:mt-5 sm:grid-cols-3 sm:gap-2.5">
        {sortedTargets.map((word) => {
          const isFound = foundWords.includes(word)
          const isHinted = hintedWords.includes(word)
          return (
            <div
              key={word}
              className={`flex min-h-10 items-center justify-center rounded-xl border px-2 py-1.5 font-mono text-xs font-bold tracking-widest transition-colors sm:min-h-11 sm:px-3 sm:py-2 sm:text-sm ${
                isFound
                  ? 'border-brand/30 bg-indigo-50 text-indigo-800'
                  : 'border-line bg-sunken text-slate-500'
              }`}
            >
              {isFound ? (
                <span>{word}</span>
              ) : (
                <span aria-label={`${word.length}-letter hidden word`} className="flex gap-1 sm:gap-1.5">
                  {word.split('').map((ch, idx) => (
                    <span
                      key={`${word}-${idx}`}
                      className={idx === 0 && isHinted ? 'text-brand' : 'text-slate-400'}
                    >
                      {idx === 0 && isHinted ? ch : '_'}
                    </span>
                  ))}
                </span>
              )}
            </div>
          )
        })}
      </div>

      {/* Celebration banner when solved */}
      {isComplete && (
        <div
          role="status"
          className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-brand/30 bg-indigo-50 px-4 py-3.5"
        >
          <div>
            <p className="text-sm font-bold text-indigo-900">
              Puzzle complete! You forged all {puzzle.words.length} words.
            </p>
            <p className="mt-0.5 text-xs text-indigo-700">
              Total puzzles solved: {solvedCount}
            </p>
          </div>
          <Button variant="primary" onClick={() => loadPuzzle(puzzleIndex + 1)}>
            Next puzzle
          </Button>
        </div>
      )}

      {/* Feedback banner */}
      <div className="mt-4 min-h-10" aria-live="polite">
        {feedback && !isComplete && (
          <p
            className={`rounded-lg border px-3.5 py-2 text-center text-sm font-medium ${feedbackClasses(feedback.tone)}`}
          >
            {feedback.message}
          </p>
        )}
      </div>

      {/* Current word builder */}
      <div className="mt-2 rounded-xl border border-line bg-surface-2 px-3 py-2.5 text-center sm:px-4 sm:py-3">
        <p className="text-xs font-medium text-slate-500">Current word</p>
        <div
          aria-live="polite"
          className="mt-1 flex min-h-9 flex-wrap items-center justify-center gap-1.5 font-mono text-xl font-bold tracking-[0.2em] text-ink sm:min-h-10 sm:text-2xl"
        >
          {currentGuess ? (
            currentGuess.split('').map((letter, idx) => (
              <span
                key={`${letter}-${idx}`}
                className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-brand/30 bg-surface text-ink shadow-sm sm:h-9 sm:w-9"
              >
                {letter}
              </span>
            ))
          ) : (
            <span className="font-sans text-sm font-normal tracking-normal text-slate-400">
              Swipe or tap letters below, or type A–Z
            </span>
          )}
        </div>
      </div>

      {/* Circular letter wheel with drag/swipe-to-connect */}
      <div
        ref={wheelRef}
        role="group"
        aria-label="Letter wheel"
        onPointerDown={handleWheelPointerDown}
        onPointerMove={handleWheelPointerMove}
        onPointerUp={handleWheelPointerUp}
        onPointerCancel={handleWheelPointerCancel}
        className="relative mx-auto mt-5 size-60 select-none touch-none rounded-full border border-line bg-surface-2 shadow-inner sm:size-64"
      >
        <svg
          viewBox={`0 0 ${WHEEL_SIZE} ${WHEEL_SIZE}`}
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 size-full text-brand"
        >
          {polylinePoints && (
            <polyline
              points={polylinePoints}
              fill="none"
              stroke="currentColor"
              strokeWidth="9"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="opacity-65"
            />
          )}
        </svg>

        {/* Centered Shuffle button */}
        <button
          type="button"
          data-wheel-shuffle="true"
          disabled={isComplete}
          onClick={handleShuffle}
          aria-label="Shuffle"
          title="Shuffle letters"
          className="absolute left-1/2 top-1/2 z-10 flex size-11 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border border-line bg-surface text-slate-600 shadow-sm transition-colors hover:border-brand hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:cursor-not-allowed disabled:opacity-45 sm:size-12"
        >
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
            className="size-5"
          >
            <path d="M16 3h5v5" />
            <path d="M4 20 21 3" />
            <path d="M21 16v5h-5" />
            <path d="M15 15l6 6" />
            <path d="M4 4l5 5" />
          </svg>
        </button>

        {/* 6 letter nodes around the wheel */}
        {tiles.map((letter, idx) => {
          const pos = NODE_POSITIONS[idx]
          const isSelected = selectedIndices.includes(idx)
          return (
            <button
              key={`${puzzle.id}-${idx}`}
              type="button"
              data-letter-index={idx}
              disabled={isComplete}
              onClick={(event) => {
                if (event.detail === 0) {
                  handleTileClick(idx)
                }
              }}
              aria-label={`Letter ${letter}`}
              aria-pressed={isSelected}
              style={{
                left: `${pos.leftPct}%`,
                top: `${pos.topPct}%`,
              }}
              className={`absolute z-10 flex size-13 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border-2 text-xl font-bold shadow-sm transition-[background-color,border-color,color,transform,box-shadow] duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand sm:size-14 sm:text-2xl ${
                isComplete
                  ? 'cursor-not-allowed border-line bg-sunken text-slate-400 opacity-45'
                  : isSelected
                    ? 'scale-105 border-brand bg-brand text-white shadow-md'
                    : 'border-slate-300 bg-surface text-ink hover:border-brand hover:bg-indigo-50'
              }`}
            >
              {letter}
            </button>
          )
        })}
      </div>

      {/* Controls */}
      <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
        <Button
          variant="primary"
          onClick={handleSubmit}
          disabled={isComplete || selectedIndices.length === 0}
        >
          Submit
        </Button>
        <Button
          variant="secondary"
          onClick={handleBackspace}
          disabled={isComplete || selectedIndices.length === 0}
        >
          Backspace
        </Button>
        <Button
          variant="secondary"
          onClick={handleClear}
          disabled={isComplete || selectedIndices.length === 0}
        >
          Clear
        </Button>
        <Button variant="ghost" onClick={handleHint} disabled={isComplete}>
          Hint
        </Button>
      </div>
    </section>
  )
}
