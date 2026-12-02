// Render docs/diagrams/*.mmd to SVG (vector) and PNG (3x, about 300 dpi at print size).
// Usage: cd docs/tools && node render-diagrams.mjs
import { readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright'

const here = dirname(fileURLToPath(import.meta.url))
const dir = join(here, '..', 'diagrams')
const mermaid = readFileSync(join(here, 'node_modules/mermaid/dist/mermaid.min.js'), 'utf8')

const browser = await chromium.launch({ channel: process.env.PW_CHANNEL })
const page = await browser.newPage({ deviceScaleFactor: 3, viewport: { width: 1400, height: 1000 } })
await page.setContent('<html><body style="margin:0;background:#fff"><div id="out"></div></body></html>')
await page.addScriptTag({ content: mermaid })
await page.evaluate(() =>
  // Neutral theme stays readable in grayscale print.
  window.mermaid.initialize({ startOnLoad: false, theme: 'neutral', fontFamily: 'Arial, sans-serif', securityLevel: 'strict', htmlLabels: false, flowchart: { htmlLabels: false } }),
)

for (const file of readdirSync(dir).filter((f) => f.endsWith('.mmd') && (!process.argv[2] || process.argv.slice(2).includes(f)))) {
  const name = file.replace(/\.mmd$/, '')
  const source = readFileSync(join(dir, file), 'utf8')
  const svg = await page.evaluate(async ([id, src]) => {
    const { svg } = await window.mermaid.render(id, src)
    document.getElementById('out').innerHTML = svg
    // Office's SVG renderer does not reliably apply Mermaid's stylesheet
    // (particularly HSL colors on cluster backgrounds and ERD rows).
    // Materialise the browser's computed presentation properties as
    // SVG attributes, with explicit RGB hex colors and no foreignObject.
    const original = document.querySelector('#out svg')
    // The neutral ER theme gives relationship labels the same color as their
    // background; make them readable in print and when the SVG is zoomed.
    original.querySelectorAll('.edgeLabel rect.background').forEach(el => el.style.setProperty('fill', '#ffffff', 'important'))
    original.querySelectorAll('.edgeLabel text, .edgeLabel tspan').forEach(el => el.style.setProperty('fill', '#202020', 'important'))
    const copy = original.cloneNode(true)
    const properties = [
      'fill', 'stroke', 'stroke-width', 'stroke-dasharray', 'stroke-linecap',
      'stroke-linejoin', 'fill-opacity', 'stroke-opacity', 'opacity',
      'font-family', 'font-size', 'font-weight', 'font-style', 'text-anchor',
      'dominant-baseline', 'alignment-baseline', 'letter-spacing', 'visibility',
    ]
    const originals = [original, ...original.querySelectorAll('*')]
    const copies = [copy, ...copy.querySelectorAll('*')]
    originals.forEach((node, i) => {
      if (node.tagName.toLowerCase() === 'style') return
      const css = getComputedStyle(node)
      const target = copies[i]
      for (const property of properties) {
        let value = css.getPropertyValue(property)
        if (!value || value === 'normal' || value === 'auto') continue
        value = value.replace(/^rgb\((\d+),\s*(\d+),\s*(\d+)\)$/, (_, r, g, b) =>
          '#' + [r, g, b].map(n => Number(n).toString(16).padStart(2, '0')).join(''))
        target.setAttribute(property, value)
        target.style.removeProperty(property)
      }
    })
    copy.querySelectorAll('style').forEach(el => el.remove())
    copy.removeAttribute('style')
    const [, , width, height] = copy.getAttribute('viewBox').split(/\s+/)
    copy.setAttribute('width', width)
    copy.setAttribute('height', height)
    return new XMLSerializer().serializeToString(copy)
  }, [`d_${name.replace(/\W/g, '_')}`, source])
  writeFileSync(join(dir, `${name}.svg`), svg)
  await page.locator('#out svg').screenshot({ path: join(dir, `${name}.png`), omitBackground: false })
  console.log('rendered', name)
}
await browser.close()
