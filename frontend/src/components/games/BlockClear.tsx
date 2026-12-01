import { useEffect, useMemo, useRef, useState } from 'react'
import { Button } from '../Button'

const GRID_SIZE = 8
const BEST_SCORE_KEY = 'chapterlab-blockclear-best'
const DRAG_THRESHOLD_PX = 6
const TOUCH_LIFT_PX = 56
const CLEAR_FLASH_MS = 240
const PLACE_POP_MS = 180

type ColorKey = 'indigo' | 'teal' | 'amber' | 'rose' | 'emerald' | 'violet'
type Board = (ColorKey | null)[][]
type CellOffset = readonly [number, number]

interface PieceDef {
  id: string
  name: string
  cells: readonly CellOffset[]
  rows: number
  cols: number
  color: ColorKey
}

interface TrayPiece extends PieceDef {
  uid: number
}

interface DragState {
  slotIndex: number
  piece: TrayPiece
  startX: number
  startY: number
  clientX: number
  clientY: number
  pointerType: string
  moved: boolean
  cellSize: number
  anchor: { row: number; col: number } | null
}

const COLOR_STYLES: Record<ColorKey, string> = {
  indigo:
    'bg-indigo-600 border-indigo-700/45 shadow-[inset_0_1px_0_rgb(255_255_255/0.25)] dark:bg-indigo-500 dark:border-indigo-300/35',
  teal: 'bg-teal-500 border-teal-600/45 shadow-[inset_0_1px_0_rgb(255_255_255/0.28)] dark:bg-teal-400 dark:border-teal-200/35',
  amber:
    'bg-amber-500 border-amber-600/45 shadow-[inset_0_1px_0_rgb(255_255_255/0.3)] dark:bg-amber-400 dark:border-amber-200/35',
  rose: 'bg-rose-500 border-rose-600/45 shadow-[inset_0_1px_0_rgb(255_255_255/0.25)] dark:bg-rose-500 dark:border-rose-300/35',
  emerald:
    'bg-emerald-500 border-emerald-600/45 shadow-[inset_0_1px_0_rgb(255_255_255/0.28)] dark:bg-emerald-500 dark:border-emerald-300/35',
  violet:
    'bg-violet-500 border-violet-600/45 shadow-[inset_0_1px_0_rgb(255_255_255/0.25)] dark:bg-violet-400 dark:border-violet-200/35',
}

const PREVIEW_STYLES: Record<ColorKey, string> = {
  indigo: 'border-indigo-500 bg-indigo-500/35 dark:border-indigo-400 dark:bg-indigo-400/40',
  teal: 'border-teal-500 bg-teal-500/35 dark:border-teal-400 dark:bg-teal-400/40',
  amber: 'border-amber-500 bg-amber-500/35 dark:border-amber-400 dark:bg-amber-400/40',
  rose: 'border-rose-500 bg-rose-500/35 dark:border-rose-400 dark:bg-rose-400/40',
  emerald: 'border-emerald-500 bg-emerald-500/35 dark:border-emerald-400 dark:bg-emerald-400/40',
  violet: 'border-violet-500 bg-violet-500/35 dark:border-violet-400 dark:bg-violet-400/40',
}

const PIECES: readonly PieceDef[] = [
  { id: 'dot', name: '1x1 block', cells: [[0, 0]], rows: 1, cols: 1, color: 'amber' },
  {
    id: 'bar-h2',
    name: '1x2 horizontal bar',
    cells: [
      [0, 0],
      [0, 1],
    ],
    rows: 1,
    cols: 2,
    color: 'teal',
  },
  {
    id: 'bar-v2',
    name: '2x1 vertical bar',
    cells: [
      [0, 0],
      [1, 0],
    ],
    rows: 2,
    cols: 1,
    color: 'teal',
  },
  {
    id: 'bar-h3',
    name: '1x3 horizontal bar',
    cells: [
      [0, 0],
      [0, 1],
      [0, 2],
    ],
    rows: 1,
    cols: 3,
    color: 'indigo',
  },
  {
    id: 'bar-v3',
    name: '3x1 vertical bar',
    cells: [
      [0, 0],
      [1, 0],
      [2, 0],
    ],
    rows: 3,
    cols: 1,
    color: 'indigo',
  },
  {
    id: 'square-2',
    name: '2x2 square',
    cells: [
      [0, 0],
      [0, 1],
      [1, 0],
      [1, 1],
    ],
    rows: 2,
    cols: 2,
    color: 'emerald',
  },
  {
    id: 'bar-h4',
    name: '1x4 horizontal bar',
    cells: [
      [0, 0],
      [0, 1],
      [0, 2],
      [0, 3],
    ],
    rows: 1,
    cols: 4,
    color: 'violet',
  },
  {
    id: 'bar-v4',
    name: '4x1 vertical bar',
    cells: [
      [0, 0],
      [1, 0],
      [2, 0],
      [3, 0],
    ],
    rows: 4,
    cols: 1,
    color: 'violet',
  },
  {
    id: 'l-small-bl',
    name: '2x2 L corner',
    cells: [
      [0, 0],
      [1, 0],
      [1, 1],
    ],
    rows: 2,
    cols: 2,
    color: 'rose',
  },
  {
    id: 'l-small-br',
    name: '2x2 mirrored L corner',
    cells: [
      [0, 1],
      [1, 0],
      [1, 1],
    ],
    rows: 2,
    cols: 2,
    color: 'amber',
  },
  {
    id: 'l-small-tl',
    name: '2x2 inverted L corner',
    cells: [
      [0, 0],
      [0, 1],
      [1, 0],
    ],
    rows: 2,
    cols: 2,
    color: 'emerald',
  },
  {
    id: 'l-tall',
    name: '3x2 L shape',
    cells: [
      [0, 0],
      [1, 0],
      [2, 0],
      [2, 1],
    ],
    rows: 3,
    cols: 2,
    color: 'rose',
  },
  {
    id: 't-shape',
    name: 'T shape',
    cells: [
      [0, 0],
      [0, 1],
      [0, 2],
      [1, 1],
    ],
    rows: 2,
    cols: 3,
    color: 'violet',
  },
  {
    id: 'corner-3-tl',
    name: '3x3 top-left corner',
    cells: [
      [0, 0],
      [0, 1],
      [0, 2],
      [1, 0],
      [2, 0],
    ],
    rows: 3,
    cols: 3,
    color: 'indigo',
  },
  {
    id: 'corner-3-br',
    name: '3x3 bottom-right corner',
    cells: [
      [0, 2],
      [1, 2],
      [2, 0],
      [2, 1],
      [2, 2],
    ],
    rows: 3,
    cols: 3,
    color: 'teal',
  },
]

let nextPieceUid = 1

function createEmptyBoard(): Board {
  return Array.from({ length: GRID_SIZE }, () =>
    Array.from({ length: GRID_SIZE }, () => null),
  )
}

function dealTray(): (TrayPiece | null)[] {
  return Array.from({ length: 3 }, () => {
    const def = PIECES[Math.floor(Math.random() * PIECES.length)]
    return { ...def, uid: nextPieceUid++ }
  })
}

function readBestScore(): number {
  try {
    const raw = window.localStorage.getItem(BEST_SCORE_KEY)
    const parsed = raw ? Number.parseInt(raw, 10) : 0
    return Number.isFinite(parsed) && parsed > 0 ? parsed : 0
  } catch {
    return 0
  }
}

function writeBestScore(score: number): void {
  try {
    window.localStorage.setItem(BEST_SCORE_KEY, String(score))
  } catch {
    // Ignore storage errors in private or restricted environments.
  }
}

function canPlace(board: Board, piece: PieceDef, row: number, col: number): boolean {
  for (const [dr, dc] of piece.cells) {
    const nr = row + dr
    const nc = col + dc
    if (nr < 0 || nr >= GRID_SIZE || nc < 0 || nc >= GRID_SIZE) return false
    if (board[nr][nc] !== null) return false
  }
  return true
}

function canFitAnywhere(board: Board, piece: PieceDef): boolean {
  for (let r = 0; r < GRID_SIZE; r++) {
    for (let c = 0; c < GRID_SIZE; c++) {
      if (canPlace(board, piece, r, c)) return true
    }
  }
  return false
}

function hasAnyLegalMove(board: Board, tray: readonly (TrayPiece | null)[]): boolean {
  return tray.some((piece) => piece !== null && canFitAnywhere(board, piece))
}

function placeAndClear(board: Board, piece: PieceDef, row: number, col: number) {
  const nextBoard: Board = board.map((line) => [...line])
  const placedKeys: string[] = []
  for (const [dr, dc] of piece.cells) {
    nextBoard[row + dr][col + dc] = piece.color
    placedKeys.push(`${row + dr},${col + dc}`)
  }

  const fullRows: number[] = []
  for (let r = 0; r < GRID_SIZE; r++) {
    if (nextBoard[r].every((cell) => cell !== null)) {
      fullRows.push(r)
    }
  }

  const fullCols: number[] = []
  for (let c = 0; c < GRID_SIZE; c++) {
    let allFilled = true
    for (let r = 0; r < GRID_SIZE; r++) {
      if (nextBoard[r][c] === null) {
        allFilled = false
        break
      }
    }
    if (allFilled) {
      fullCols.push(c)
    }
  }

  const clearedSet = new Set<string>()
  for (const r of fullRows) {
    for (let c = 0; c < GRID_SIZE; c++) {
      nextBoard[r][c] = null
      clearedSet.add(`${r},${c}`)
    }
  }
  for (const c of fullCols) {
    for (let r = 0; r < GRID_SIZE; r++) {
      nextBoard[r][c] = null
      clearedSet.add(`${r},${c}`)
    }
  }

  const survivingPlaced = new Set(placedKeys.filter((key) => !clearedSet.has(key)))
  const clearedLines = fullRows.length + fullCols.length
  const placementPoints = piece.cells.length * 10
  const comboBonus = clearedLines > 1 ? (clearedLines - 1) * 50 : 0
  const lineBonus = clearedLines > 0 ? clearedLines * 100 + comboBonus : 0

  return {
    nextBoard,
    clearedLines,
    lineBonus,
    pointsEarned: placementPoints + lineBonus,
    clearedCells: clearedSet,
    placedCells: survivingPlaced,
  }
}

function firstAvailableSlot(tray: readonly (TrayPiece | null)[]): number | null {
  const idx = tray.findIndex((p) => p !== null)
  return idx === -1 ? null : idx
}

export function BlockClear() {
  const [board, setBoard] = useState<Board>(createEmptyBoard)
  const [tray, setTray] = useState<(TrayPiece | null)[]>(dealTray)
  const [selectedSlot, setSelectedSlot] = useState<number | null>(0)
  const [hoverCell, setHoverCell] = useState<{ row: number; col: number } | null>(null)
  const [dragState, setDragState] = useState<DragState | null>(null)
  const [clearingCells, setClearingCells] = useState<Set<string>>(() => new Set())
  const [placedCells, setPlacedCells] = useState<Set<string>>(() => new Set())
  const [score, setScore] = useState(0)
  const [bestScore, setBestScore] = useState<number>(readBestScore)
  const [statusBanner, setStatusBanner] = useState<string | null>(null)
  const [gameOver, setGameOver] = useState(false)

  const boardRef = useRef<HTMLDivElement | null>(null)
  const dragRef = useRef<DragState | null>(null)
  const bannerTimerRef = useRef<number | null>(null)
  const clearTimerRef = useRef<number | null>(null)
  const placeTimerRef = useRef<number | null>(null)

  useEffect(() => {
    return () => {
      if (bannerTimerRef.current !== null) {
        window.clearTimeout(bannerTimerRef.current)
      }
      if (clearTimerRef.current !== null) {
        window.clearTimeout(clearTimerRef.current)
      }
      if (placeTimerRef.current !== null) {
        window.clearTimeout(placeTimerRef.current)
      }
    }
  }, [])

  const activeSlot = useMemo(() => {
    if (selectedSlot !== null && tray[selectedSlot] !== null) {
      return selectedSlot
    }
    return firstAvailableSlot(tray)
  }, [selectedSlot, tray])

  const selectedPiece = activeSlot !== null ? tray[activeSlot] : null
  const isDraggingPiece = dragState !== null && dragState.moved
  const previewPiece = isDraggingPiece ? dragState.piece : selectedPiece
  const previewAnchor = isDraggingPiece ? dragState.anchor : hoverCell

  const preview = useMemo(() => {
    const cells = new Set<string>()
    const clearRows = new Set<number>()
    const clearCols = new Set<number>()

    if (!previewAnchor || !previewPiece || gameOver) {
      return { cells, valid: false, clearRows, clearCols }
    }

    const valid = canPlace(board, previewPiece, previewAnchor.row, previewAnchor.col)
    for (const [dr, dc] of previewPiece.cells) {
      const nr = previewAnchor.row + dr
      const nc = previewAnchor.col + dc
      if (nr >= 0 && nr < GRID_SIZE && nc >= 0 && nc < GRID_SIZE) {
        cells.add(`${nr},${nc}`)
      }
    }

    if (valid) {
      for (let r = 0; r < GRID_SIZE; r++) {
        let full = true
        for (let c = 0; c < GRID_SIZE; c++) {
          if (board[r][c] === null && !cells.has(`${r},${c}`)) {
            full = false
            break
          }
        }
        if (full) clearRows.add(r)
      }
      for (let c = 0; c < GRID_SIZE; c++) {
        let full = true
        for (let r = 0; r < GRID_SIZE; r++) {
          if (board[r][c] === null && !cells.has(`${r},${c}`)) {
            full = false
            break
          }
        }
        if (full) clearCols.add(c)
      }
    }

    return { cells, valid, clearRows, clearCols }
  }, [board, gameOver, previewAnchor, previewPiece])

  const pieceFits = useMemo(
    () => tray.map((piece) => (piece !== null ? canFitAnywhere(board, piece) : false)),
    [board, tray],
  )

  function showBanner(message: string) {
    if (bannerTimerRef.current !== null) {
      window.clearTimeout(bannerTimerRef.current)
    }
    setStatusBanner(message)
    bannerTimerRef.current = window.setTimeout(() => {
      setStatusBanner(null)
      bannerTimerRef.current = null
    }, 2400)
  }

  function placePiece(slotIndex: number, piece: TrayPiece, row: number, col: number): boolean {
    if (gameOver) return false
    if (!canPlace(board, piece, row, col)) return false

    const {
      nextBoard,
      clearedLines,
      lineBonus,
      pointsEarned,
      clearedCells,
      placedCells: newlyPlaced,
    } = placeAndClear(board, piece, row, col)

    const nextScore = score + pointsEarned
    setBoard(nextBoard)
    setScore(nextScore)
    setHoverCell(null)

    if (clearTimerRef.current !== null) {
      window.clearTimeout(clearTimerRef.current)
      clearTimerRef.current = null
    }
    if (clearedCells.size > 0) {
      setClearingCells(clearedCells)
      clearTimerRef.current = window.setTimeout(() => {
        setClearingCells(new Set())
        clearTimerRef.current = null
      }, CLEAR_FLASH_MS)
    } else {
      setClearingCells(new Set())
    }

    if (placeTimerRef.current !== null) {
      window.clearTimeout(placeTimerRef.current)
      placeTimerRef.current = null
    }
    if (newlyPlaced.size > 0) {
      setPlacedCells(newlyPlaced)
      placeTimerRef.current = window.setTimeout(() => {
        setPlacedCells(new Set())
        placeTimerRef.current = null
      }, PLACE_POP_MS)
    } else {
      setPlacedCells(new Set())
    }

    if (nextScore > bestScore) {
      setBestScore(nextScore)
      writeBestScore(nextScore)
    }

    if (clearedLines >= 2) {
      showBanner(`Combo! Cleared ${clearedLines} lines (+${lineBonus})`)
    } else if (clearedLines === 1) {
      showBanner(`Cleared 1 line (+${lineBonus})`)
    }

    const updatedTray = tray.map((item, idx) => (idx === slotIndex ? null : item))
    const allPlaced = updatedTray.every((item) => item === null)
    const nextTray = allPlaced ? dealTray() : updatedTray

    setTray(nextTray)
    setSelectedSlot(firstAvailableSlot(nextTray))

    if (!hasAnyLegalMove(nextBoard, nextTray)) {
      setGameOver(true)
    }

    return true
  }

  const placePieceRef = useRef(placePiece)
  useEffect(() => {
    placePieceRef.current = placePiece
  })

  function computeDragSnap(
    clientX: number,
    clientY: number,
    pointerType: string,
    piece: PieceDef,
  ): { cellSize: number; anchor: { row: number; col: number } | null } {
    const rect = boardRef.current?.getBoundingClientRect()
    if (!rect || rect.width <= 0) {
      return { cellSize: 40, anchor: null }
    }
    const cellSize = rect.width / GRID_SIZE
    const effectiveY = pointerType === 'touch' ? clientY - TOUCH_LIFT_PX : clientY
    const anchorCol = Math.round((clientX - rect.left) / cellSize - piece.cols / 2)
    const anchorRow = Math.round((effectiveY - rect.top) / cellSize - piece.rows / 2)
    const overlapsBoard =
      anchorRow + piece.rows > 0 &&
      anchorRow < GRID_SIZE &&
      anchorCol + piece.cols > 0 &&
      anchorCol < GRID_SIZE

    return {
      cellSize,
      anchor: overlapsBoard ? { row: anchorRow, col: anchorCol } : null,
    }
  }

  const isPointerTracking = dragState !== null

  useEffect(() => {
    if (!isPointerTracking) return

    function handlePointerMove(e: PointerEvent) {
      const current = dragRef.current
      if (!current) return

      const moved =
        current.moved ||
        Math.hypot(e.clientX - current.startX, e.clientY - current.startY) > DRAG_THRESHOLD_PX
      const { cellSize, anchor } = computeDragSnap(
        e.clientX,
        e.clientY,
        current.pointerType,
        current.piece,
      )

      const next: DragState = {
        ...current,
        clientX: e.clientX,
        clientY: e.clientY,
        moved,
        cellSize,
        anchor: moved ? anchor : null,
      }
      dragRef.current = next
      setDragState(next)
    }

    function handlePointerUp(e: PointerEvent) {
      const current = dragRef.current
      dragRef.current = null
      setDragState(null)

      if (!current || !current.moved) return
      const { anchor } = computeDragSnap(e.clientX, e.clientY, current.pointerType, current.piece)
      if (anchor) {
        placePieceRef.current(current.slotIndex, current.piece, anchor.row, anchor.col)
      }
    }

    function handlePointerCancel() {
      dragRef.current = null
      setDragState(null)
    }

    window.addEventListener('pointermove', handlePointerMove)
    window.addEventListener('pointerup', handlePointerUp)
    window.addEventListener('pointercancel', handlePointerCancel)
    return () => {
      window.removeEventListener('pointermove', handlePointerMove)
      window.removeEventListener('pointerup', handlePointerUp)
      window.removeEventListener('pointercancel', handlePointerCancel)
    }
  }, [isPointerTracking])

  function handleTrayPointerDown(
    e: React.PointerEvent<HTMLButtonElement>,
    idx: number,
    piece: TrayPiece | null,
  ) {
    if (gameOver || piece === null) return
    if (e.pointerType === 'mouse' && e.button !== 0) return

    setSelectedSlot(idx)
    setHoverCell(null)

    const rect = boardRef.current?.getBoundingClientRect()
    const cellSize = rect && rect.width > 0 ? rect.width / GRID_SIZE : 40
    const next: DragState = {
      slotIndex: idx,
      piece,
      startX: e.clientX,
      startY: e.clientY,
      clientX: e.clientX,
      clientY: e.clientY,
      pointerType: e.pointerType,
      moved: false,
      cellSize,
      anchor: null,
    }
    dragRef.current = next
    setDragState(next)
  }

  function handlePlace(row: number, col: number) {
    if (activeSlot === null || !selectedPiece) return
    placePiece(activeSlot, selectedPiece, row, col)
  }

  function resetGame() {
    if (bannerTimerRef.current !== null) {
      window.clearTimeout(bannerTimerRef.current)
      bannerTimerRef.current = null
    }
    if (clearTimerRef.current !== null) {
      window.clearTimeout(clearTimerRef.current)
      clearTimerRef.current = null
    }
    if (placeTimerRef.current !== null) {
      window.clearTimeout(placeTimerRef.current)
      placeTimerRef.current = null
    }
    dragRef.current = null
    setDragState(null)
    setClearingCells(new Set())
    setPlacedCells(new Set())
    setBoard(createEmptyBoard())
    setTray(dealTray())
    setSelectedSlot(0)
    setHoverCell(null)
    setScore(0)
    setStatusBanner(null)
    setGameOver(false)
  }

  const ghostTop =
    dragState && dragState.moved
      ? dragState.pointerType === 'touch'
        ? dragState.clientY - TOUCH_LIFT_PX
        : dragState.clientY
      : 0

  return (
    <div className="mx-auto w-full max-w-[26rem] rounded-2xl border border-line bg-surface p-3 shadow-sm sm:p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2 sm:gap-3">
        <div className="flex items-center gap-3.5 sm:gap-4">
          <div>
            <p className="eyebrow text-slate-500">Score</p>
            <p className="text-xl font-bold tabular-nums text-ink">{score.toLocaleString()}</p>
          </div>
          <div className="h-7 w-px bg-line" aria-hidden="true" />
          <div>
            <p className="eyebrow text-slate-500">Best</p>
            <p className="text-xl font-bold tabular-nums text-ink">{bestScore.toLocaleString()}</p>
          </div>
        </div>
        <Button variant="secondary" onClick={resetGame} className="min-h-9 px-3 py-1.5 text-xs">
          New game
        </Button>
      </div>

      <div className="mb-2.5 min-h-8 sm:mb-3" aria-live="polite">
        {statusBanner ? (
          <div className="rounded-lg border border-brand/30 bg-indigo-50 px-3 py-1.5 text-center text-xs font-semibold text-indigo-800 dark:border-brand/40 dark:bg-indigo-50 dark:text-indigo-900">
            {statusBanner}
          </div>
        ) : (
          <p className="py-1.5 text-center text-xs text-slate-500">
            Drag a piece onto the board, or select one and tap a cell.
          </p>
        )}
      </div>

      <div
        className="mx-auto w-full rounded-xl border border-line bg-sunken p-1.5 sm:p-2"
        onMouseLeave={() => setHoverCell(null)}
      >
        <div
          ref={boardRef}
          className="grid aspect-square w-full grid-cols-8 gap-1 sm:gap-1.5"
          role="grid"
          aria-label="8 by 8 block puzzle board"
        >
          {board.map((rowCells, r) =>
            rowCells.map((cellColor, c) => {
              const key = `${r},${c}`
              const isPreview = preview.cells.has(key)
              const willClear = preview.clearRows.has(r) || preview.clearCols.has(c)
              const isClearing = clearingCells.has(key)
              const isJustPlaced = placedCells.has(key)

              let cellClass =
                'border-line/70 bg-surface hover:border-slate-300 dark:hover:border-slate-500'
              if (cellColor !== null) {
                cellClass = COLOR_STYLES[cellColor]
              }
              if (isJustPlaced && cellColor !== null) {
                cellClass = `${cellClass} scale-[1.04] brightness-110`
              }
              if (isClearing) {
                cellClass =
                  'border-amber-300 bg-amber-200/90 scale-90 shadow-[0_0_12px_rgb(251_191_36/0.65)] dark:border-amber-300 dark:bg-amber-300/75'
              }
              if (isPreview && previewPiece) {
                cellClass = preview.valid
                  ? PREVIEW_STYLES[previewPiece.color]
                  : 'border-red-500/80 bg-red-500/30 dark:border-red-400 dark:bg-red-500/35'
              }
              if (willClear && !isPreview && cellColor !== null) {
                cellClass = `${cellClass} ring-2 ring-inset ring-white/85 brightness-110 dark:ring-white/80`
              }

              return (
                <button
                  key={key}
                  type="button"
                  disabled={gameOver}
                  aria-label={`Row ${r + 1}, Column ${c + 1}`}
                  onMouseEnter={() => {
                    if (!dragRef.current?.moved) {
                      setHoverCell({ row: r, col: c })
                    }
                  }}
                  onFocus={() => setHoverCell({ row: r, col: c })}
                  onClick={() => handlePlace(r, c)}
                  className={`aspect-square w-full rounded-[5px] border transition-all duration-150 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand disabled:cursor-default sm:rounded-md ${cellClass}`}
                />
              )
            }),
          )}
        </div>
      </div>

      {gameOver && (
        <div
          role="status"
          className="mt-3 flex flex-col items-center gap-3 rounded-xl border border-line bg-surface-2 p-4 text-center sm:mt-4"
        >
          <div>
            <p className="text-base font-semibold text-ink">No moves left</p>
            <p className="mt-0.5 text-sm text-slate-600">
              Final score:{' '}
              <span className="font-bold tabular-nums text-ink">{score.toLocaleString()}</span>
              {score > 0 && score === bestScore ? ' · New best!' : ''}
            </p>
          </div>
          <Button onClick={resetGame}>Play again</Button>
        </div>
      )}

      <div className="mt-3 sm:mt-4">
        <p className="eyebrow mb-2 text-slate-500">Piece tray</p>
        <div className="grid grid-cols-3 gap-1.5 sm:gap-2.5">
          {tray.map((piece, idx) => {
            const isSelected = activeSlot === idx && piece !== null && !gameOver
            const isBeingDragged = isDraggingPiece && dragState.slotIndex === idx
            const canFit = pieceFits[idx]

            return (
              <button
                key={piece ? piece.uid : `empty-${idx}`}
                type="button"
                disabled={piece === null || gameOver}
                aria-label={`Piece ${idx + 1}`}
                aria-pressed={isSelected}
                title={piece ? piece.name : undefined}
                onPointerDown={(e) => handleTrayPointerDown(e, idx, piece)}
                onClick={() => setSelectedSlot(idx)}
                className={`flex min-h-20 touch-none select-none items-center justify-center rounded-xl border p-1.5 transition-all duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:cursor-default sm:min-h-24 sm:p-2.5 ${
                  piece === null
                    ? 'border-dashed border-line bg-sunken/60'
                    : isSelected
                      ? 'cursor-grab border-brand bg-indigo-50/80 ring-2 ring-brand/30 active:cursor-grabbing dark:bg-indigo-50/40'
                      : 'cursor-grab border-line bg-surface-2 hover:border-slate-300 active:cursor-grabbing dark:hover:border-slate-500'
                } ${
                  isBeingDragged
                    ? 'scale-95 opacity-25'
                    : piece !== null && !canFit && !gameOver
                      ? 'opacity-50'
                      : ''
                }`}
              >
                {piece !== null ? (
                  <div
                    className="grid gap-0.5 sm:gap-1"
                    style={{
                      gridTemplateColumns: `repeat(${piece.cols}, auto)`,
                      gridTemplateRows: `repeat(${piece.rows}, auto)`,
                    }}
                    aria-hidden="true"
                  >
                    {Array.from({ length: piece.rows * piece.cols }, (_, cellIdx) => {
                      const r = Math.floor(cellIdx / piece.cols)
                      const c = cellIdx % piece.cols
                      const filled = piece.cells.some(([pr, pc]) => pr === r && pc === c)
                      return (
                        <span
                          key={cellIdx}
                          className={
                            filled
                              ? `h-3 w-3 rounded-[3px] border sm:h-4 sm:w-4 sm:rounded-[4px] ${COLOR_STYLES[piece.color]}`
                              : 'h-3 w-3 sm:h-4 sm:w-4'
                          }
                        />
                      )
                    })}
                  </div>
                ) : (
                  <span className="text-xs text-slate-400" aria-hidden="true">
                    Placed
                  </span>
                )}
              </button>
            )
          })}
        </div>
      </div>

      {isDraggingPiece && (
        <div
          aria-hidden="true"
          className="pointer-events-none fixed z-50 drop-shadow-[0_14px_24px_rgb(15_23_42/0.32)]"
          style={{
            left: dragState.clientX,
            top: ghostTop,
            transform: 'translate(-50%, -50%) scale(1.04)',
          }}
        >
          <div
            className="grid"
            style={{
              gridTemplateColumns: `repeat(${dragState.piece.cols}, ${dragState.cellSize}px)`,
              gridTemplateRows: `repeat(${dragState.piece.rows}, ${dragState.cellSize}px)`,
            }}
          >
            {Array.from(
              { length: dragState.piece.rows * dragState.piece.cols },
              (_, cellIdx) => {
                const r = Math.floor(cellIdx / dragState.piece.cols)
                const c = cellIdx % dragState.piece.cols
                const filled = dragState.piece.cells.some(([pr, pc]) => pr === r && pc === c)
                return (
                  <div key={cellIdx} className="p-[2px] sm:p-[3px]">
                    {filled ? (
                      <div
                        className={`h-full w-full rounded-[5px] border sm:rounded-md ${COLOR_STYLES[dragState.piece.color]}`}
                      />
                    ) : null}
                  </div>
                )
              },
            )}
          </div>
        </div>
      )}
    </div>
  )
}
