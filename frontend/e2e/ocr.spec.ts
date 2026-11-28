import { expect, test } from '@playwright/test'

// Text recognition downloads its English model (~10 MB) on first use, so allow time.
test.setTimeout(180_000)

test('scanned PDF pages are read with text recognition', async ({ page, browser, browserName }, info) => {
  test.skip(browserName !== 'chromium' || info.project.name !== 'desktop', 'PDF printing needs desktop Chromium')

  // Build a scan: a screenshot of printed text, placed as the only content of a PDF page.
  const maker = await browser.newPage({ viewport: { width: 900, height: 500 } })
  await maker.setContent(
    `<body style="margin:40px;font:28px Georgia,serif;line-height:1.5;background:#fff;color:#000">
      <p>Consideration is something of value given in exchange for a promise.</p>
      <p>Past consideration is generally not good consideration.</p></body>`,
  )
  const image = (await maker.screenshot()).toString('base64')
  await maker.setContent(`<body style="margin:0"><img src="data:image/png;base64,${image}" style="width:100%"></body>`)
  const scan = await maker.pdf({ width: '900px', height: '500px', printBackground: true })
  await maker.close()

  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
  await page.goto('/lessons/new')
  await page.getByLabel('Title', { exact: true }).fill(`Scanned ${Date.now()}`)
  await page.getByLabel('Choose material files').setInputFiles([{ name: 'scan.pdf', mimeType: 'application/pdf', buffer: scan }])

  const queue = page.getByRole('list', { name: 'Files being added' })
  await expect(queue.getByText('Ready to save')).toBeVisible({ timeout: 150_000 })
  await expect(queue.getByText(/1 scanned page was read with text recognition/)).toBeVisible()
  await page.getByRole('button', { name: 'Create lesson with 1 file' }).click()
  await expect(page).toHaveURL(/\/lessons\/[^/]+$/)

  await page.getByRole('button', { name: 'Read scan.pdf' }).click()
  await expect(page.getByRole('dialog').getByText(/something of value given in exchange/i)).toBeVisible()
})
