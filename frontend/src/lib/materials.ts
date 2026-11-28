import type { components } from '../api/schema'

export type MaterialInput = components['schemas']['MaterialInput']
export type MaterialKind = MaterialInput['kind']

// Sized for long readings: casebooks and full textbooks, read page by page in the browser.
export const MAX_FILE_BYTES = 150 * 1024 * 1024
export const MAX_PDF_PAGES = 2000
const SECTION_LENGTH = 4000
export const ACCEPT = '.pdf,.docx,.txt,.md'

export type ReadMaterial = MaterialInput & { charCount: number; warning?: string }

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
 * `onProgress` reports "page 12 of 480" style progress for long PDFs.
 */
export async function readMaterial(file: File, onProgress?: (done: number, total: number) => void): Promise<ReadMaterial> {
  if (file.size === 0) throw new Error('This file is empty.')
  if (file.size > MAX_FILE_BYTES) throw new Error('Choose a file smaller than 150 MB, or split it by chapter.')
  const kind = sourceKind(file)

  let sections: { label: string; text: string }[]
  let warning: string | undefined
  if (kind === 'pdf') {
    const pdfjs = await import('pdfjs-dist')
    const { default: workerUrl } = await import('pdfjs-dist/build/pdf.worker.min.mjs?url')
    pdfjs.GlobalWorkerOptions.workerSrc = workerUrl
    const task = pdfjs.getDocument({ data: await file.arrayBuffer() })
    try {
      const doc = await task.promise
      if (doc.numPages > MAX_PDF_PAGES) {
        throw new Error(`This PDF has ${doc.numPages.toLocaleString()} pages. Split it into files of up to ${MAX_PDF_PAGES.toLocaleString()} pages.`)
      }
      sections = []
      for (let i = 1; i <= doc.numPages; i++) {
        const page = await doc.getPage(i)
        const content = await page.getTextContent()
        const text = content.items
          .filter((item) => 'str' in item)
          .map((item) => `${item.str}${item.hasEOL ? '\n' : ' '}`)
          .join('')
          .replace(/[ \t]+\n/g, '\n')
          .trim()
        sections.push({ label: `Page ${i}`, text })
        page.cleanup()
        onProgress?.(i, doc.numPages)
      }
    } finally {
      await task.destroy()
    }
    const empty = sections.filter((section) => !section.text).length
    if (empty === sections.length) {
      throw new Error('No selectable text found. Scanned PDFs need text recognition (OCR) before import.')
    }
    if (empty) warning = `${empty} of ${sections.length} pages have no selectable text (images or scans) and are skipped.`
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
  return { name: file.name.replace(/[\r\n]+/g, ' ').slice(0, 200), kind, sections, charCount, warning }
}
