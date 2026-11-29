/**
 * Mark likely headings in text read from a PDF as lines starting with "## ".
 *
 * The server cuts study parts at these lines (backend/app/generation/parts.py), so a part
 * ends where a chapter, article or case starts instead of wherever a page ends. Signals, in
 * order of trust: the PDF's own bookmarks, legal and outline heading patterns, then text set
 * clearly larger than the body. Scanned pages have no font sizes, so only the first two apply.
 */

export type Line = { text: string; size: number | null }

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

export function isHeading(line: Line, body: number | null, bookmarks: Set<string> = new Set()): boolean {
  const text = line.text.trim()
  if (text.length < 2 || text.length > MAX_HEADING || !/\p{L}/u.test(text)) return false
  if (bookmarks.has(normalize(text))) return true
  if (text.length <= 100 && PATTERNS.some((pattern) => pattern.test(text))) return true
  // Larger than the body and shaped like a title, not a sentence running on.
  return Boolean(line.size && body && line.size >= body * 1.2 && text.length <= 100 && !/[,;]$/.test(text))
}

/**
 * Join each page's lines back into text, marking headings.
 * `bookmarks` maps a page index to the bookmark titles that point at that page.
 */
export function markPages(pages: Line[][], bookmarks: Map<number, string[]> = new Map()): string[] {
  const body = bodySize(pages)
  return pages.map((lines, index) => {
    const titles = new Set((bookmarks.get(index) ?? []).map(normalize))
    return lines
      .map((line) => (isHeading(line, body, titles) ? `${MARK}${line.text.trim()}` : line.text))
      .join('\n')
      .replace(/[ \t]+\n/g, '\n')
      .trim()
  })
}

/** Split plain text (scanned pages) into lines with no size information. */
export const plainLines = (text: string): Line[] => text.split('\n').map((t) => ({ text: t, size: null }))

/** Show text without heading markup, for readers and source passages. */
export const withoutMarkup = (text: string) => text.replace(/^## /gm, '')
