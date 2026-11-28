export const NOTES_MAX = 6000

const MAX_FILE_BYTES = 20 * 1024 * 1024
const MAX_PDF_PAGES = 150
const SECTION_LENGTH = 2400

export type ImportedMaterial = {
  id: string
  name: string
  kind: 'page' | 'section'
  sections: string[]
  warning?: string
}

/** Keep paragraphs intact when possible; long paragraphs are split at whitespace. */
export function splitSections(text: string): string[] {
  const sections: string[] = []
  let section = ''
  for (let paragraph of text.trim().split(/\n\s*\n/)) {
    paragraph = paragraph.trim()
    if (!paragraph) continue
    if (section && section.length + paragraph.length + 2 > SECTION_LENGTH) {
      sections.push(section)
      section = ''
    }
    while (paragraph.length > SECTION_LENGTH) {
      const boundary = paragraph.lastIndexOf(' ', SECTION_LENGTH)
      const cut = boundary > 0 ? boundary : SECTION_LENGTH
      sections.push(paragraph.slice(0, cut).trim())
      paragraph = paragraph.slice(cut).trim()
    }
    if (paragraph) section += `${section ? '\n\n' : ''}${paragraph}`
  }
  if (section) sections.push(section)
  return sections
}

function sourceKind(file: File): 'pdf' | 'docx' | 'text' {
  if (/\.pdf$/i.test(file.name)) return 'pdf'
  if (/\.docx$/i.test(file.name)) return 'docx'
  if (/\.(txt|md)$/i.test(file.name)) return 'text'
  throw new Error('Choose a PDF, DOCX, TXT or Markdown file.')
}

export async function readMaterial(file: File): Promise<ImportedMaterial> {
  if (file.size === 0) throw new Error('This file is empty.')
  if (file.size > MAX_FILE_BYTES) throw new Error('Choose a file smaller than 20 MB.')
  const source = sourceKind(file)

  let sections: string[]
  let warning: string | undefined
  if (source === 'pdf') {
    const pdfjs = await import('pdfjs-dist')
    const { default: workerUrl } = await import('pdfjs-dist/build/pdf.worker.min.mjs?url')
    pdfjs.GlobalWorkerOptions.workerSrc = workerUrl
    const task = pdfjs.getDocument({ data: await file.arrayBuffer() })
    try {
      const document = await task.promise
      if (document.numPages > MAX_PDF_PAGES) {
        throw new Error('Choose a PDF with at most 150 pages, or split it by chapter first.')
      }
      sections = []
      for (let i = 1; i <= document.numPages; i++) {
        const page = await document.getPage(i)
        const content = await page.getTextContent()
        const text = content.items
          .filter((item) => 'str' in item)
          .map((item) => `${item.str}${item.hasEOL ? '\n' : ' '}`)
          .join('')
          .trim()
        sections.push(text)
        page.cleanup()
      }
    } finally {
      await task.destroy()
    }
    if (!sections.some(Boolean)) {
      throw new Error('No selectable text found. Scanned PDFs need text recognition before import.')
    }
    const empty = sections.filter((section) => !section).length
    if (empty) warning = `${empty} of ${sections.length} pages contain no selectable text and will be omitted.`
  } else if (source === 'docx') {
    const mammoth = await import('mammoth')
    const result = await mammoth.extractRawText({ arrayBuffer: await file.arrayBuffer() })
    sections = splitSections(result.value)
  } else {
    sections = splitSections(await file.text())
  }

  if (!sections.length) throw new Error('No readable text was found in this document.')
  return {
    id: crypto.randomUUID(),
    name: file.name,
    kind: source === 'pdf' ? 'page' : 'section',
    sections,
    warning,
  }
}

export function rangeText(material: ImportedMaterial, from: number, to: number): string {
  return material.sections.slice(from - 1, to).filter(Boolean).join('\n\n')
}

export function referenceText(material: ImportedMaterial, from: number, to: number, excerpt: string): string {
  const name = material.name.replace(/[\r\n]+/g, ' ')
  const location = from === to ? `${material.kind} ${from}` : `${material.kind}s ${from} to ${to}`
  return `Source: ${name} (${location})\n\n${excerpt.trim()}`
}

export function appendReference(notes: string, reference: string): string {
  return notes.trim() ? `${notes}\n\n${reference}` : reference
}
