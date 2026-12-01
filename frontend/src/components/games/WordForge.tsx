import { useCallback, useEffect, useState } from 'react'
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

const STORAGE_KEY = 'chapterlab-wordforge-solved'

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

  const sortedTargets = [...puzzle.words].sort(
    (a, b) => a.length - b.length || a.localeCompare(b),
  )
  const isComplete = foundWords.length === puzzle.words.length
  const currentGuess = selectedIndices.map((idx) => tiles[idx]).join('')
  const progressPct = Math.round((foundWords.length / puzzle.words.length) * 100)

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
    setTiles((prev) => shuffleLetters(prev))
    setSelectedIndices([])
  }, [])

  const handleSubmit = useCallback(() => {
    if (isComplete) return
    if (currentGuess.length === 0) return
    if (currentGuess.length < 3) {
      setFeedback({ tone: 'info', message: 'Words must be at least 3 letters.' })
      return
    }
    if (foundWords.includes(currentGuess)) {
      setFeedback({ tone: 'info', message: `Already found ${currentGuess}` })
      setSelectedIndices([])
      return
    }
    if (!puzzle.words.includes(currentGuess)) {
      setFeedback({ tone: 'error', message: `"${currentGuess}" is not in this puzzle` })
      setSelectedIndices([])
      return
    }
    recordFoundWord(currentGuess, `Nice! Found ${currentGuess}`)
  }, [currentGuess, foundWords, isComplete, puzzle.words, recordFoundWord])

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

  return (
    <section
      aria-label="Word Forge puzzle"
      className="mx-auto w-full max-w-2xl rounded-2xl border border-line bg-surface p-5 shadow-sm sm:p-6"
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
      <div className="mt-5 grid grid-cols-2 gap-2.5 sm:grid-cols-3">
        {sortedTargets.map((word) => {
          const isFound = foundWords.includes(word)
          const isHinted = hintedWords.includes(word)
          return (
            <div
              key={word}
              className={`flex min-h-11 items-center justify-center rounded-xl border px-3 py-2 font-mono text-sm font-bold tracking-widest transition-colors ${
                isFound
                  ? 'border-brand/30 bg-indigo-50 text-indigo-800'
                  : 'border-line bg-sunken text-slate-500'
              }`}
            >
              {isFound ? (
                <span>{word}</span>
              ) : (
                <span aria-label={`${word.length}-letter hidden word`} className="flex gap-1.5">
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
      <div className="mt-2 rounded-xl border border-line bg-surface-2 px-4 py-3 text-center">
        <p className="text-xs font-medium text-slate-500">Current word</p>
        <div
          aria-live="polite"
          className="mt-1 flex min-h-10 items-center justify-center gap-1.5 font-mono text-2xl font-bold tracking-[0.2em] text-ink"
        >
          {currentGuess ? (
            currentGuess.split('').map((letter, idx) => (
              <span
                key={`${letter}-${idx}`}
                className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-brand/30 bg-surface text-ink shadow-sm"
              >
                {letter}
              </span>
            ))
          ) : (
            <span className="font-sans text-sm font-normal tracking-normal text-slate-400">
              Tap letters below or type A–Z
            </span>
          )}
        </div>
      </div>

      {/* 6 clickable letter tiles */}
      <div className="mt-4 grid grid-cols-6 gap-2 sm:gap-3" role="group" aria-label="Letter tiles">
        {tiles.map((letter, idx) => {
          const isUsed = selectedIndices.includes(idx)
          return (
            <button
              key={`${puzzle.id}-${idx}`}
              type="button"
              disabled={isUsed || isComplete}
              onClick={() => handleTileClick(idx)}
              aria-label={`Letter ${letter}`}
              className={`flex aspect-square items-center justify-center rounded-xl border text-xl font-bold transition-[background-color,border-color,transform,opacity] duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand sm:text-2xl ${
                isUsed || isComplete
                  ? 'cursor-not-allowed border-line bg-sunken text-slate-400 opacity-45'
                  : 'border-slate-300 bg-surface text-ink shadow-sm hover:border-brand hover:bg-indigo-50 active:translate-y-0.5'
              }`}
            >
              {letter}
            </button>
          )
        })}
      </div>

      {/* Controls */}
      <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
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
        <Button variant="secondary" onClick={handleShuffle} disabled={isComplete}>
          Shuffle
        </Button>
        <Button variant="ghost" onClick={handleHint} disabled={isComplete}>
          Hint
        </Button>
      </div>
    </section>
  )
}
