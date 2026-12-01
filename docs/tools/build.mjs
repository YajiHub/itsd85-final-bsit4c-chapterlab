// Build the ChapterLab documentation set from docs/src/*.md.
//   cd docs/tools && npm ci && node render-diagrams.mjs && node build.mjs
// For each document it writes <out>/<name>.html (editable source), <name>.pdf (A4, embedded
// fonts, chapter bookmarks, roman front-matter and arabic body page numbers) and, when
// LibreOffice is installed, <name>.docx.
//
// Markdown extensions:
//   {{include generated/x.md}}      inline a generated table file
//   [[toc]] [[figures]] [[tables]]  contents lists with page numbers (two pass)
//   <!-- body -->                   front matter ends here; arabic page 1 starts here
//   <!-- pagebreak -->              force a new page
//   ![Figure 4.1. Caption](path)    numbered figure with caption
//   **Table 4.1.** Caption          numbered table caption (paragraph before the table)
import { execFileSync } from 'node:child_process'
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, extname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { marked } from 'marked'
import { PDFDocument, StandardFonts, rgb } from 'pdf-lib'
import { chromium } from 'playwright'

const here = dirname(fileURLToPath(import.meta.url))
const docs = resolve(here, '..')
const src = join(docs, 'src')

const DOCUMENTS = [
  { name: 'system-documentation', out: '01-system-documentation', file: 'ChapterLab_SystemDocumentation', style: 'manual' },
  { name: 'user-manual', out: '02-user-manual', file: 'ChapterLab_UserManual', style: 'manual' },
  { name: 'paper', out: '04-paper', file: 'ChapterLab_Paper', style: 'ieee' },
]
const only = process.argv[2]
// Submission copies: DOCS_AUTHOR fills the name line of each title page and DOCS_OUT writes the
// files outside docs/, so names never land in the repository.
const AUTHOR = process.env.DOCS_AUTHOR
const OUT_ROOT = process.env.DOCS_OUT ? resolve(process.env.DOCS_OUT) : docs

const MANUAL_CSS = `
@page { size: A4; margin: 1in 1in 1in 1.5in; }
html { font-family: 'Times New Roman', Times, serif; font-size: 12pt; color: #000; }
body { margin: 0; line-height: 1.5; text-align: justify; hyphens: auto; }
h1 { font-size: 14pt; font-weight: bold; text-align: center; text-transform: uppercase; margin: 0 0 18pt; break-before: page; line-height: 1.3; }
h1.unnumbered { text-transform: none; }
h2 { font-size: 12pt; font-weight: bold; margin: 14pt 0 6pt; break-after: avoid; }
h3 { font-size: 12pt; font-weight: bold; font-style: italic; margin: 12pt 0 4pt; break-after: avoid; }
p { margin: 0 0 8pt; text-indent: 0; orphans: 3; widows: 3; }
ul, ol { margin: 0 0 8pt 0; padding-left: 24pt; }
li { margin: 0 0 3pt; }
table { border-collapse: collapse; width: 100%; margin: 4pt 0 12pt; line-height: 1.15; font-size: 10pt; text-align: left; break-inside: auto; }
th, td { border: 0.75pt solid #000; padding: 3pt 5pt; vertical-align: top; }
th { background: #e6e6e6; font-weight: bold; }
tr { break-inside: avoid; }
p.caption, figcaption { font-size: 11pt; line-height: 1.2; text-align: center; margin: 6pt 0 4pt; break-after: avoid; }
figure { margin: 10pt 0 14pt; text-align: center; break-inside: avoid; }
figure img { max-width: 100%; max-height: 7.2in; }
figure.shot img { max-height: 5.4in; border: 0.75pt solid #999; }
code { font-family: Consolas, 'Courier New', monospace; font-size: 10pt; }
pre { font-family: Consolas, 'Courier New', monospace; font-size: 9pt; line-height: 1.2; border: 0.75pt solid #999; padding: 6pt; white-space: pre-wrap; break-inside: avoid; text-align: left; }
blockquote { margin: 0 0 8pt 24pt; font-style: italic; }
.titlepage { text-align: center; line-height: 1.4; break-after: page; padding-top: 0.6in; }
.titlepage .t { font-size: 18pt; font-weight: bold; margin: 0.6in 0 0.3in; }
.titlepage p { text-align: center; }
.toc { line-height: 1.6; }
.toc div { display: flex; gap: 4pt; }
.toc div span.dots { flex: 1; border-bottom: 1pt dotted #000; margin-bottom: 5pt; }
.toc div.l2 { padding-left: 18pt; }
.pagebreak { break-after: page; }
.mark { font-size: 1px; color: #fff; line-height: 0; }
.sign { margin-top: 30pt; }
`

const IEEE_CSS = `
@page { size: A4; margin: 0.75in 0.6in 1in 0.6in; }
html { font-family: 'Times New Roman', Times, serif; font-size: 10pt; color: #000; }
body { margin: 0; line-height: 1.2; text-align: justify; hyphens: auto; }
.front { column-span: all; text-align: center; margin-bottom: 10pt; }
.front h1 { font-size: 22pt; font-weight: normal; margin: 0 0 8pt; text-transform: none; break-before: auto; }
.front p { text-align: center; margin: 0 0 4pt; }
main { columns: 2; column-gap: 0.25in; }
h2 { font-size: 10pt; font-weight: normal; font-variant: small-caps; text-align: center; margin: 10pt 0 4pt; break-after: avoid; }
h3 { font-size: 10pt; font-style: italic; font-weight: normal; margin: 8pt 0 3pt; break-after: avoid; }
p { margin: 0 0 5pt; text-indent: 1em; }
p.abstract, p.keywords { text-indent: 0; font-weight: bold; font-size: 9pt; }
ul, ol { margin: 0 0 5pt; padding-left: 14pt; }
table { border-collapse: collapse; width: 100%; font-size: 8pt; margin: 3pt 0 8pt; break-inside: avoid; }
th, td { border-top: 0.5pt solid #000; border-bottom: 0.5pt solid #000; padding: 2pt 3pt; text-align: left; vertical-align: top; }
p.caption { text-indent: 0; text-align: center; font-size: 8pt; font-variant: small-caps; margin: 6pt 0 2pt; break-after: avoid; }
figure { margin: 6pt 0; break-inside: avoid; text-align: center; }
figure img { max-width: 100%; }
figure:not(.shot) { column-span: all; margin: 8pt 0 10pt; }
figure:not(.shot) img { max-width: 88%; max-height: 3.3in; }
figure:not(.shot) figcaption { text-align: center; }
figcaption { font-size: 8pt; text-align: left; margin-top: 3pt; }
code { font-family: Consolas, monospace; font-size: 8pt; }
.tblwrap { break-inside: avoid; }
.refs p { text-indent: -1.6em; padding-left: 1.6em; font-size: 8pt; margin-bottom: 2pt; }
.mark { font-size: 1px; color: #fff; line-height: 0; }
`

const roman = (n) => {
  const map = [[10, 'x'], [9, 'ix'], [5, 'v'], [4, 'iv'], [1, 'i']]
  let out = ''
  for (const [v, s] of map) while (n >= v) { out += s; n -= v }
  return out
}

function dataUri(path) {
  const type = { '.png': 'image/png', '.svg': 'image/svg+xml', '.jpg': 'image/jpeg' }[extname(path).toLowerCase()]
  return `data:${type};base64,${readFileSync(path).toString('base64')}`
}

function slug(s) {
  return s.toLowerCase().replace(/<[^>]+>/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')
}

function render(doc) {
  let md = readFileSync(join(src, `${doc.name}.md`), 'utf8')
  while (/\{\{include ([^}]+)\}\}/.test(md)) {
    md = md.replace(/\{\{include ([^}]+)\}\}/g, (_, p) => readFileSync(join(src, p.trim()), 'utf8'))
  }
  if (AUTHOR) md = md.replace(/_{10,}<br>/, `${AUTHOR}<br>`)
  const headings = []
  const figures = []
  const tables = []
  let markN = 0
  const mark = (kind, text) => {
    const id = `m${++markN}`
    return { id, html: `<span class="mark">§${id}§</span>` }
  }
  const renderer = new marked.Renderer()
  renderer.heading = function ({ tokens, depth }) {
    const text = this.parser.parseInline(tokens)
    const plain = text.replace(/<[^>]+>/g, '')
    const m = mark()
    const unnumbered = /^(Abstract|Acknowledg|Table of Contents|List of|References|Appendix|Approval)/i.test(plain)
    if (depth <= 2) headings.push({ depth, text: plain, id: m.id })
    // School format: "CHAPTER 1" on its own line above the chapter title.
    const chapter = doc.style === 'manual' && depth === 1 && text.match(/^Chapter (\d+) (.+)$/)
    const shown = chapter ? `Chapter ${chapter[1]}<br>${chapter[2]}` : text
    return `<h${depth} id="${slug(plain)}" class="${unnumbered && depth === 1 ? 'unnumbered' : ''}">${m.html}${shown}</h${depth}>\n`
  }
  renderer.image = function ({ href, text }) {
    const path = resolve(src, href)
    const m = mark()
    if (/^(Figure|Fig\.)/.test(text)) figures.push({ text, id: m.id })
    const shot = /screens\//.test(href) ? ' class="shot"' : ''
    return `<figure${shot}><img src="${dataUri(path)}" alt="${text.replace(/"/g, '')}"><figcaption>${m.html}${text}</figcaption></figure>`
  }
  renderer.paragraph = function ({ tokens }) {
    const html = this.parser.parseInline(tokens)
    const t = html.match(/^<strong>(Table [\dA-Z]+\.\d+\.|TABLE [IVX]+\.?)<\/strong>/)
    if (t) {
      const m = mark()
      tables.push({ text: html.replace(/<[^>]+>/g, ''), id: m.id })
      return `<p class="caption">${m.html}${html}</p>\n`
    }
    return `<p>${html}</p>\n`
  }
  marked.use({ renderer, gfm: true })
  const [front, body] = md.includes('<!-- body -->') ? md.split('<!-- body -->') : ['', md]
  const bodyMark = `<span class="mark">§BODY§</span>`
  let html = marked.parse(front) + marked.parse(body).replace(/(<h1[^>]*>)/, `$1${bodyMark}`)
  html = html.replaceAll('<!-- pagebreak -->', '<div class="pagebreak"></div>')
  html = html.replace(/(<p class="caption">(?:(?!<\/p>)[\s\S])*<\/p>\s*)(<table>[\s\S]*?<\/table>)/g, '<div class="tblwrap">$1$2</div>')
  return { html, headings, figures, tables }
}

function list(entries, pages, kind) {
  return `<div class="toc">${entries
    .map((e) => `<div class="l${e.depth ?? 1}"><span>${e.text}</span><span class="dots"></span><span>${pages[e.id] ?? ''}</span></div>`)
    .join('')}</div>`
}

function page(doc, rendered, pages = {}) {
  const css = doc.style === 'ieee' ? IEEE_CSS : MANUAL_CSS + (doc.name === 'user-manual' ? `
figure.shot img { max-height: 2.85in; }
figure { margin: 5pt 0 8pt; }
` : '')
  let html = rendered.html
  html = html.replace('<p>[[toc]]</p>', list(rendered.headings.filter((h) => !/^Table of Contents/.test(h.text)), pages))
  html = html.replace('<p>[[figures]]</p>', list(rendered.figures, pages))
  html = html.replace('<p>[[tables]]</p>', list(rendered.tables, pages))
  if (doc.style === 'ieee') {
    const [front, rest] = html.split('<!--columns-->')
    html = `<div class="front">${front}</div><main>${rest}</main>`
  }
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>${doc.file}</title><style>${css}</style></head><body>${html}</body></html>`
}

async function pdfText(buffer) {
  const pdfjs = await import('pdfjs-dist/legacy/build/pdf.mjs')
  const pdf = await pdfjs.getDocument({ data: new Uint8Array(buffer) }).promise
  const out = []
  for (let i = 1; i <= pdf.numPages; i++) {
    const content = await (await pdf.getPage(i)).getTextContent()
    out.push(content.items.map((it) => it.str).join(''))
  }
  return out
}

async function stampNumbers(buffer, bodyStart, style) {
  const pdf = await PDFDocument.load(buffer)
  const font = await pdf.embedFont(StandardFonts.TimesRoman)
  pdf.getPages().forEach((p, i) => {
    if (style === 'ieee' || i === 0) return // no number on the title page
    const label = i < bodyStart ? roman(i + 1) : String(i - bodyStart + 1)
    const { width } = p.getSize()
    const size = 11
    // centered within the text block (left margin 1.5in, right 1in)
    const center = (108 + (width - 72)) / 2
    p.drawText(label, { x: center - font.widthOfTextAtSize(label, size) / 2, y: 40, size, font, color: rgb(0, 0, 0) })
  })
  return Buffer.from(await pdf.save())
}

const browser = await chromium.launch({ channel: process.env.PW_CHANNEL })
const tab = await browser.newPage()
for (const doc of DOCUMENTS.filter((d) => !only || d.name === only)) {
  const outDir = join(OUT_ROOT, doc.out)
  mkdirSync(outDir, { recursive: true })
  const rendered = render(doc)
  const print = async (html) => {
    await tab.setContent(html, { waitUntil: 'load' })
    return tab.pdf({ format: 'A4', printBackground: true, preferCSSPageSize: true, outline: true, tagged: true })
  }
  // Pass 1: find the page of every heading, figure and table marker.
  const first = await print(page(doc, rendered, Object.fromEntries([...rendered.headings, ...rendered.figures, ...rendered.tables].map((e) => [e.id, '00']))))
  const texts = await pdfText(first)
  const bodyStart = Math.max(0, texts.findIndex((t) => t.includes('§BODY§')))
  const pages = {}
  texts.forEach((t, i) => {
    for (const m of t.matchAll(/§(m\d+)§/gi)) pages[m[1].toLowerCase()] ??= i < bodyStart ? roman(i + 1) : String(i - bodyStart + 1)
  })
  // Pass 2: same layout with the real numbers.
  // Markers are invisible but would leak into the PDF outline, copied text and the DOCX.
  const html = page(doc, rendered, pages).replace(/<span class="mark">§[^§]+§<\/span>/g, '')
  writeFileSync(join(outDir, `${doc.file}.html`), html)
  const pdf = await stampNumbers(await print(html), bodyStart, doc.style)
  writeFileSync(join(outDir, `${doc.file}.pdf`), pdf)
  console.log(`${doc.file}.pdf: ${texts.length} pages (front matter ${bodyStart})`)
  const soffice = ['C:/Program Files/LibreOffice/program/soffice.exe', '/usr/bin/soffice'].find(existsSync)
  if (soffice && process.env.DOCS_PDF_ONLY !== '1') {
    execFileSync(soffice, ['--headless', '--infilter=HTML (StarWriter)', '--convert-to', 'docx:MS Word 2007 XML', '--outdir', outDir, join(outDir, `${doc.file}.html`)], { stdio: 'ignore' })
    console.log(`${doc.file}.docx written`)
    if (doc.style === 'ieee') {
      // LibreOffice writes one column; reshape the paper into IEEE A4 two columns (python-docx).
      const docx = join(outDir, `${doc.file}.docx`)
      execFileSync('python', [join(here, 'ieee_docx.py'), docx, docx], { stdio: 'ignore' })
      console.log(`${doc.file}.docx reshaped to IEEE two columns`)
    }
  }
}
await browser.close()
