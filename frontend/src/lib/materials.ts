import type { components } from '../api/schema'
import { markPages, plainLines, type Line } from './headings'

export type MaterialInput = components['schemas']['MaterialInput']
export type MaterialKind = MaterialInput['kind']

// Sized for long readings: casebooks and full textbooks, read page by page in the browser.
export const MAX_FILE_BYTES = 150 * 1024 * 1024
export const MAX_PDF_PAGES = 2000
// Text recognition runs on the device at roughly 1 to 3 seconds a page, so cap it per file.
export const MAX_OCR_PAGES = 300
const MIN_PAGE_TEXT = 20
const SECTION_LENGTH = 4000
export const ACCEPT = '.pdf,.docx,.txt,.md'

export type ReadMaterial = MaterialInput & { charCount: number; warning?: string; ocrPages?: number }
export type ReadProgress = (done: number, total: number, phase: 'read' | 'ocr') => void

/** Keep paragraphs intact when possible; long paragraphs are split at whitespace. */
export function splitSections(text: string, size = SECTION_LENGTH): string[] {
  const sections: string[] = []
  let section = ''
  for (let paragraph of text.trim().split(/\n\s*\n/)) {
    paragraph = paragraph.trim()
    if (!paragraph) continue
    if (section && section.length + paragraph.length + 2 > size) {
      sections.push(section)
      section = ''
    }
    while (paragraph.length > size) {
      const boundary = paragraph.lastIndexOf(' ', size)
      const cut = boundary > 0 ? boundary : size
      sections.push(paragraph.slice(0, cut).trim())
      paragraph = paragraph.slice(cut).trim()
    }
    if (paragraph) section += `${section ? '\n\n' : ''}${paragraph}`
  }
  if (section) sections.push(section)
  return sections
}

function sourceKind(file: File): MaterialKind {
  if (/\.pdf$/i.test(file.name)) return 'pdf'
  if (/\.docx$/i.test(file.name)) return 'docx'
  if (/\.(txt|md)$/i.test(file.name)) return 'text'
  throw new Error('Choose a PDF, Word (.docx), text or Markdown file.')
}

/**
 * Extract text in the browser so files never leave the device; only the text is uploaded.
 * `onProgress` reports "page 12 of 480" style progress for long PDFs, then text recognition
 * progress for scanned pages.
 */
export async function readMaterial(file: File, onProgress?: ReadProgress): Promise<ReadMaterial> {
  if (file.size === 0) throw new Error('This file is empty.')
  if (file.size > MAX_FILE_BYTES) throw new Error('Choose a file smaller than 150 MB, or split it by chapter.')
  const kind = sourceKind(file)

  let sections: { label: string; text: string }[]
  let warning: string | undefined
  let ocrPages = 0
  if (kind === 'pdf') {
    const pdfjs = await import('pdfjs-dist')
    const { default: workerUrl } = await import('pdfjs-dist/build/pdf.worker.min.mjs?url')
    // Browsers that loaded the worker before nginx served .mjs as JavaScript cached that broken
    // response for a year under the same name; the query gives them a fresh cache entry.
    pdfjs.GlobalWorkerOptions.workerSrc = `${workerUrl}?v=2`
    const task = pdfjs.getDocument({ data: await file.arrayBuffer() })
    try {
      const doc = await task.promise
      if (doc.numPages > MAX_PDF_PAGES) {
        throw new Error(`This PDF has ${doc.numPages.toLocaleString()} pages. Split it into files of up to ${MAX_PDF_PAGES.toLocaleString()} pages.`)
      }
      // Keep each line's font size so headings can be marked once the body size is known.
      const pageLines: Line[][] = []
      for (let i = 1; i <= doc.numPages; i++) {
        const page = await doc.getPage(i)
        const content = await page.getTextContent()
        const lines: Line[] = []
        let line: Line = { text: '', size: null }
        // A PDF starts a new text item at every font change, even inside a word ("i" + bold
        // "f"), so a space goes in only where the page leaves a gap or starts a new row.
        let prev: { end: number; y: number } | null = null
        for (const item of content.items) {
          if (!('str' in item)) continue
          const size = Math.abs(item.transform[3]) || item.height || null
          const [x, y] = [item.transform[4], item.transform[5]]
          if (prev && item.str && !/\s$/.test(line.text) && !/^\s/.test(item.str)) {
            const em = size ?? 10
            const newRow = Math.abs(y - prev.y) > em * 0.5
            if (newRow || x - prev.end > em * 0.15) line.text += ' '
          }
          line.text += item.str
          if (item.str.trim() && line.y == null) line.y = y
          if (item.str) prev = { end: x + item.width, y }
          if (item.str.trim() && size) line.size = Math.max(line.size ?? 0, size)
          if (item.hasEOL) {
            lines.push(line)
            line = { text: '', size: null }
            prev = null
          }
        }
        if (line.text.trim()) lines.push(line)
        pageLines.push(lines)
        page.cleanup()
        onProgress?.(i, doc.numPages, 'read')
      }
      const texts = markPages(pageLines, await bookmarkPages(doc))
      sections = texts.map((text, i) => ({ label: `Page ${i + 1}`, text }))

      // Scanned pages are images: recognise their text on the device.
      const scanned = sections.flatMap((section, index) => (section.text.length < MIN_PAGE_TEXT ? [index] : []))
      const toRead = scanned.slice(0, MAX_OCR_PAGES)
      if (toRead.length) {
        const recognised = await recognisePages(doc, toRead, (done) => onProgress?.(done, toRead.length, 'ocr'))
        for (const [index, text] of recognised) {
          if (text.length >= MIN_PAGE_TEXT) {
            sections[index] = { label: sections[index].label, text: markPages([plainLines(text)])[0] }
            ocrPages++
          }
        }
      }
      const skipped = scanned.length - toRead.length
      const notes: string[] = []
      if (ocrPages) notes.push(`${ocrPages} scanned ${ocrPages === 1 ? 'page was' : 'pages were'} read with text recognition; check names and numbers.`)
      if (skipped) notes.push(`${skipped} more scanned pages were skipped (limit ${MAX_OCR_PAGES} per file). Split the file to read them.`)
      if (notes.length) warning = notes.join(' ')
    } finally {
      await task.destroy()
    }
    const empty = sections.filter((section) => !section.text).length
    if (empty === sections.length) {
      throw new Error('No text could be read from this PDF, even with text recognition. Try a clearer scan.')
    }
    if (empty && !warning) warning = `${empty} of ${sections.length} pages have no readable text and are skipped.`
  } else {
    let raw: string
    if (kind === 'docx') {
      const mammoth = await import('mammoth')
      raw = (await mammoth.extractRawText({ arrayBuffer: await file.arrayBuffer() })).value
    } else {
      raw = await file.text()
    }
    sections = splitSections(raw).map((text, i) => ({ label: `Section ${i + 1}`, text }))
  }

  const charCount = sections.reduce((sum, section) => sum + section.text.length, 0)
  if (!charCount) throw new Error('No readable text was found in this document.')
  return { name: file.name.replace(/[\r\n]+/g, ' ').slice(0, 200), kind, sections, charCount, warning, ocrPages }
}

type PdfDoc = Awaited<ReturnType<(typeof import('pdfjs-dist'))['getDocument']>['promise']>

const MAX_BOOKMARKS = 2000

/** Map page index to the titles of the PDF bookmarks that point at it. Best effort: a broken
 * outline only means headings are found from patterns and font sizes instead. */
async function bookmarkPages(doc: PdfDoc): Promise<Map<number, string[]>> {
  const pages = new Map<number, string[]>()
  try {
    const queue = [...((await doc.getOutline()) ?? [])]
    for (let seen = 0; queue.length && seen < MAX_BOOKMARKS; seen++) {
      const item = queue.shift()!
      queue.push(...(item.items ?? []))
      const dest = typeof item.dest === 'string' ? await doc.getDestination(item.dest) : item.dest
      const ref = dest?.[0]
      if (!ref || !item.title) continue
      const index = typeof ref === 'number' ? ref : await doc.getPageIndex(ref)
      pages.set(index, [...(pages.get(index) ?? []), item.title])
    }
  } catch {
    // Outline missing or malformed: keep whatever was resolved.
  }
  return pages
}

/** Render each page to a canvas and run Tesseract on it. Loaded only when a PDF has scans. */
async function recognisePages(doc: PdfDoc, indexes: number[], onPage: (done: number) => void) {
  const { createWorker } = await import('tesseract.js')
  const worker = await createWorker('eng')
  const results = new Map<number, string>()
  const canvas = document.createElement('canvas')
  const context = canvas.getContext('2d')
  if (!context) throw new Error('This browser cannot read scanned pages.')
  try {
    for (const [done, index] of indexes.entries()) {
      const page = await doc.getPage(index + 1)
      // About 200 dpi: sharp enough for body text without huge canvases.
      const viewport = page.getViewport({ scale: 2 })
      canvas.width = Math.floor(viewport.width)
      canvas.height = Math.floor(viewport.height)
      await page.render({ canvasContext: context, viewport, canvas }).promise
      const { data } = await worker.recognize(canvas)
      results.set(index, cleanOcr(data.text))
      page.cleanup()
      onPage(done + 1)
    }
  } finally {
    await worker.terminate()
    canvas.width = canvas.height = 0
  }
  return results
}

/** Join words hyphenated across lines and single line breaks inside paragraphs. */
export function cleanOcr(text: string): string {
  return text
    .replace(/-\n(?=[a-z])/g, '')
    .replace(/[ \t]+/g, ' ')
    .replace(/([^\n])\n(?!\n)/g, '$1 ')
    .replace(/\n{3,}/g, '\n\n')
    .trim()
}
