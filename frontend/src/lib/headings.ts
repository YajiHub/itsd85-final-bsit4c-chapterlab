/**
 * Mark likely headings in text read from a PDF as lines starting with "## ".
 *
 * The server cuts study parts at these lines (backend/app/generation/parts.py), so a part
 * ends where a chapter, article or case starts instead of wherever a page ends. Signals, in
 * order of trust: the PDF's own bookmarks, legal and outline heading patterns, then text set
 * clearly larger than the body. Scanned pages have no font sizes, so only the first two apply.
 */

/** `y` is the PDF baseline of the line's first text (larger is higher up the page). */
export type Line = { text: string; size: number | null; y?: number | null }

// A gap this much larger than the page's usual line spacing ends a paragraph.
const PARAGRAPH_GAP = 1.3

/** Indexes of lines that start a new paragraph: after a larger than usual vertical gap. */
function paragraphStarts(lines: Line[]): Set<number> {
  const gaps: { index: number; gap: number }[] = []
  let prev: number | null = null
  lines.forEach((line, index) => {
    if (line.y == null || !line.text.trim()) return
    if (prev != null && prev > line.y) gaps.push({ index, gap: prev - line.y })
    prev = line.y
  })
  if (gaps.length < 2) return new Set()
  const sorted = gaps.map((g) => g.gap).sort((a, b) => a - b)
  const usual = sorted[Math.floor((sorted.length - 1) / 2)]
  return new Set(gaps.filter((g) => g.gap > usual * PARAGRAPH_GAP).map((g) => g.index))
}

const MARK = '## '
const MAX_HEADING = 120

// Structure words that open a heading in casebooks, codes and textbooks.
const PATTERNS = [
  /^(chapter|part|title|book|article|art\.|section|sec\.|rule|canon|lesson|unit|module)\s+[0-9ivxlcdm]+\b/i,
  /^G\.\s?R\.\s?No\./i,
  /^(DECISION|RESOLUTION|SYLLABUS|DISSENTING OPINION|CONCURRING OPINION|SEPARATE OPINION)$/,
  /^\d+(\.\d+)+\.?\s+\S/, // 2.1 Data management
]

const normalize = (text: string) => text.replace(/\s+/g, ' ').trim().toLowerCase()

/** The size most body text is set in: the length-weighted median of line sizes. */
export function bodySize(pages: Line[][]): number | null {
  const sized = pages.flat().filter((line) => line.size && line.text.trim())
  if (!sized.length) return null
  sized.sort((a, b) => (a.size ?? 0) - (b.size ?? 0))
  const total = sized.reduce((sum, line) => sum + line.text.length, 0)
  let seen = 0
  for (const line of sized) {
    seen += line.text.length
    if (seen * 2 >= total) return line.size
  }
  return sized[sized.length - 1].size
}

// A title wraps to one or two lines; this many larger lines in a row are a paragraph set in
// larger type (a call-out or example on a slide), not headings.
const MAX_TITLE_LINES = 2

type Kind = 'named' | 'sized' | null

/** 'named' by a bookmark or a heading pattern, 'sized' by larger type alone, or null. */
function headingKind(line: Line, body: number | null, bookmarks: Set<string>): Kind {
  const text = line.text.trim()
  if (text.length < 2 || text.length > MAX_HEADING || !/\p{L}/u.test(text)) return null
  if (bookmarks.has(normalize(text))) return 'named'
  if (text.length <= 100 && PATTERNS.some((pattern) => pattern.test(text))) return 'named'
  // Larger than the body and shaped like a title, not a sentence running on or continuing.
  return isLarge(line, body) && text.length <= 100 && !/[,;]$/.test(text) && !/^\p{Ll}/u.test(text)
    ? 'sized'
    : null
}

const isLarge = (line: Line, body: number | null) => Boolean(line.size && body && line.size >= body * 1.2)

export function isHeading(line: Line, body: number | null, bookmarks: Set<string> = new Set()): boolean {
  return headingKind(line, body, bookmarks) !== null
}

/**
 * Heading flags for a page's lines. Lines in larger type that run on for more lines than a
 * title wraps to are a paragraph, so none of them is a heading by size alone.
 */
function headingFlags(lines: Line[], body: number | null, bookmarks: Set<string>): boolean[] {
  const kinds = lines.map((line) => headingKind(line, body, bookmarks))
  const flags = kinds.map((kind) => kind !== null)
  let run: number[] = []
  const close = () => {
    if (run.length > MAX_TITLE_LINES) run.forEach((i) => kinds[i] === 'sized' && (flags[i] = false))
    run = []
  }
  lines.forEach((line, i) => {
    if (!line.text.trim()) return
    const large = kinds[i] !== 'named' && isLarge(line, body)
    if (!large || (run.length && lines[run[0]].size !== line.size)) close()
    if (large) run.push(i)
  })
  close()
  return flags
}

/**
 * Join each page's lines back into text, marking headings.
 * `bookmarks` maps a page index to the bookmark titles that point at that page.
 */
export function markPages(pages: Line[][], bookmarks: Map<number, string[]> = new Map()): string[] {
  const body = bodySize(pages)
  return pages.map((lines, index) => {
    const titles = new Set((bookmarks.get(index) ?? []).map(normalize))
    const starts = paragraphStarts(lines)
    const flags = headingFlags(lines, body, titles)
    // Paragraphs and headings are separated by a blank line, which the server uses to number
    // paragraphs; without it a whole page becomes one paragraph and citations get coarse.
    let afterHeading = false
    return lines
      .map((line, i) => {
        const heading = flags[i]
        const text = heading ? `${MARK}${line.text.trim()}` : line.text
        const breakBefore = i > 0 && (heading || afterHeading || starts.has(i))
        if (line.text.trim()) afterHeading = heading
        return breakBefore ? `\n${text}` : text
      })
      .join('\n')
      .replace(/[ \t]+\n/g, '\n')
      .replace(/\n{3,}/g, '\n\n')
      .trim()
  })
}

/** Split plain text (scanned pages) into lines with no size information. */
export const plainLines = (text: string): Line[] => text.split('\n').map((t) => ({ text: t, size: null }))

/** Show text without heading markup, for readers and source passages. */
export const withoutMarkup = (text: string) => text.replace(/^## /gm, '')
