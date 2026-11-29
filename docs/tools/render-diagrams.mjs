// Render docs/diagrams/*.mmd to SVG (vector) and PNG (3x, about 300 dpi at print size).
// Usage: cd docs/tools && node render-diagrams.mjs
import { readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright'

const here = dirname(fileURLToPath(import.meta.url))
const dir = join(here, '..', 'diagrams')
const mermaid = readFileSync(join(here, 'node_modules/mermaid/dist/mermaid.min.js'), 'utf8')

const browser = await chromium.launch()
const page = await browser.newPage({ deviceScaleFactor: 3, viewport: { width: 1400, height: 1000 } })
await page.setContent('<html><body style="margin:0;background:#fff"><div id="out"></div></body></html>')
await page.addScriptTag({ content: mermaid })
await page.evaluate(() =>
  // Neutral theme stays readable in grayscale print.
  window.mermaid.initialize({ startOnLoad: false, theme: 'neutral', fontFamily: 'Arial, sans-serif', securityLevel: 'strict' }),
)

for (const file of readdirSync(dir).filter((f) => f.endsWith('.mmd'))) {
  const name = file.replace(/\.mmd$/, '')
  const source = readFileSync(join(dir, file), 'utf8')
  const svg = await page.evaluate(async ([id, src]) => {
    const { svg } = await window.mermaid.render(id, src)
    document.getElementById('out').innerHTML = svg
    return svg
  }, [`d_${name.replace(/\W/g, '_')}`, source])
  writeFileSync(join(dir, `${name}.svg`), svg)
  await page.locator('#out svg').screenshot({ path: join(dir, `${name}.png`), omitBackground: false })
  console.log('rendered', name)
}
await browser.close()
