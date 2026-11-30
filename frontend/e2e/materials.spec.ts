import { expect, test } from '@playwright/test'

test('create a lesson from several materials, split a long one into parts, read and remove', async ({ page }) => {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
  await page.goto('/lessons/new')

  const title = `Casebook ${Date.now()}`
  await page.getByLabel('Title', { exact: true }).fill(title)

  // A long reading (far beyond one AI request) plus a short handout.
  const paragraph = 'The offeror is master of the offer and may prescribe the manner of acceptance. '
  const longText = Array.from({ length: 40 }, (_, i) => `Case ${i + 1}. ${paragraph.repeat(12)}`).join('\n\n')
  await page.getByLabel('Choose material files').setInputFiles([
    { name: 'casebook.txt', mimeType: 'text/plain', buffer: Buffer.from(longText) },
    { name: 'handout.md', mimeType: 'text/markdown', buffer: Buffer.from('Consideration must be bargained for.') },
  ])
  const queue = page.getByRole('list', { name: 'Files being added' })
  await expect(queue.getByText('Ready to save')).toHaveCount(2)
  await page.getByRole('button', { name: 'Create lesson with 2 files' }).click()

  await expect(page).toHaveURL(/\/lessons\/[^/]+$/)
  const materials = page.getByRole('region', { name: 'Materials' })
  await expect(materials.getByText('casebook.txt', { exact: true })).toBeVisible()
  await expect(materials.getByText('handout.md', { exact: true })).toBeVisible()

  // The long file becomes several labelled parts; the handout is its own part.
  const parts = page.getByRole('region', { name: 'Study parts' }).getByRole('listitem')
  // Parts load after the lesson, so wait for the last one before counting.
  await expect(parts.filter({ hasText: 'handout.md' })).toHaveCount(1)
  expect(await parts.count()).toBeGreaterThan(2)
  await expect(parts.filter({ hasText: 'casebook.txt' }).first()).toBeVisible()

  // Read a material in the viewer and search inside it.
  await materials.getByRole('button', { name: 'Read handout.md' }).click()
  const viewer = page.getByRole('dialog', { name: 'handout.md' })
  await expect(viewer.getByText('Consideration must be bargained for.')).toBeVisible()
  await viewer.getByLabel('Search in this material').fill('nothing like this')
  await expect(viewer.getByText('0 matches')).toBeVisible()
  await viewer.getByRole('button', { name: 'Close' }).click()
  await expect(viewer).toHaveCount(0)

  // Removing asks first, then the parts are recalculated.
  const before = await parts.count()
  await materials.getByRole('button', { name: 'Remove handout.md' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Remove material' }).click()
  await expect(materials.getByText('handout.md', { exact: true })).toHaveCount(0)
  await expect(parts).toHaveCount(before - 1)

  // Add another material straight from the lesson page.
  await page.getByLabel('Choose material files').setInputFiles([
    { name: 'notes.txt', mimeType: 'text/plain', buffer: Buffer.from('Promissory estoppel protects reliance.') },
  ])
  await expect(materials.getByText('notes.txt', { exact: true }).first()).toBeVisible()
  await expect(parts).toHaveCount(before)
})

test('PDF parts are named after the headings found in the file', async ({ page, browser, browserName }, info) => {
  test.skip(browserName !== 'chromium' || info.project.name !== 'desktop', 'PDF printing needs desktop Chromium')

  // A printed PDF whose headings are larger than the body text, like a casebook chapter.
  const body = 'The offeror is master of the offer and may prescribe the manner of acceptance. '.repeat(40)
  const maker = await browser.newPage()
  await maker.setContent(
    `<body style="font:11pt Georgia,serif">
      <h1 style="font-size:24pt">Chapter 1. Formation of Contracts</h1><p>${body}</p>
      <h2 style="font-size:18pt;page-break-before:always">Art. 1156. Obligations</h2><p>${body}</p></body>`,
  )
  const file = await maker.pdf({ format: 'A4' })
  await maker.close()

  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
  await page.goto('/lessons/new')
  await page.getByLabel('Title', { exact: true }).fill(`Headings ${Date.now()}`)
  await page.getByLabel('Choose material files').setInputFiles([{ name: 'chapter.pdf', mimeType: 'application/pdf', buffer: file }])
  await expect(page.getByRole('list', { name: 'Files being added' }).getByText('Ready to save')).toBeVisible()
  await page.getByRole('button', { name: 'Create lesson with 1 file' }).click()
  await expect(page).toHaveURL(/\/lessons\/[^/]+$/)

  const parts = page.getByRole('region', { name: 'Study parts' }).getByRole('listitem')
  await expect(parts.filter({ hasText: 'chapter.pdf · pages 1-2 · Chapter 1. Formation of Contracts' })).toHaveCount(1)

  // The reader shows headings as plain text, without the markup.
  await page.getByRole('button', { name: 'Read chapter.pdf' }).click()
  const viewer = page.getByRole('dialog', { name: 'chapter.pdf' })
  await expect(viewer).toContainText('Art. 1156. Obligations')
  await expect(viewer).not.toContainText('## ')
})

test('PDF paragraphs stay separate so questions cite the right one', async ({ page, browser, browserName }, info) => {
  test.skip(browserName !== 'chromium' || info.project.name !== 'desktop', 'PDF printing needs desktop Chromium')

  // Printed paragraphs are separated by space, not blank lines; each must become its own paragraph.
  const tcp = 'TCP opens a connection with a three way handshake before any data flows between the two programs. '.repeat(3)
  const udp = 'UDP sends each datagram on its own, with no handshake, no acknowledgments and no retransmission. '.repeat(3)
  const maker = await browser.newPage()
  await maker.setContent(
    `<body style="font:11pt/1.45 Georgia,serif"><h2 style="font-size:16pt">Transport Protocols</h2>
     <p style="margin:0 0 8pt">${tcp}</p><p style="margin:0 0 8pt">${udp}</p></body>`,
  )
  const file = await maker.pdf({ format: 'A4' })
  await maker.close()

  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
  await page.goto('/lessons/new')
  await page.getByLabel('Title', { exact: true }).fill(`Paragraphs ${Date.now()}`)
  await page.getByLabel('Choose material files').setInputFiles([{ name: 'transport.pdf', mimeType: 'application/pdf', buffer: file }])
  await expect(page.getByRole('list', { name: 'Files being added' }).getByText('Ready to save')).toBeVisible()
  await page.getByRole('button', { name: 'Create lesson with 1 file' }).click()
  await expect(page).toHaveURL(/\/lessons\/[^/]+$/)

  await page.getByRole('button', { name: 'Read transport.pdf' }).click()
  const text = await page.getByRole('dialog', { name: 'transport.pdf' }).locator('.whitespace-pre-wrap').first().innerText()
  const blocks = text.split(/\n\s*\n/).map((block) => block.replace(/\s+/g, ' ').trim())
  expect(blocks).toEqual(['Transport Protocols', tcp.trim(), udp.trim()])
})

test('a paragraph set in larger type stays one paragraph, not a heading per line', async ({ page, browser, browserName }, info) => {
  test.skip(browserName !== 'chromium' || info.project.name !== 'desktop', 'PDF printing needs desktop Chromium')

  // Slides and handouts often set an example or call-out in larger type than the body.
  const body = 'Freedom of expression protects the exchange of ideas between citizens and the state. '.repeat(4)
  const callout =
    'Imagine that the government introduces a new policy that increases taxes to fund roads. Some citizens disagree ' +
    'and organize a peaceful rally, publish articles and express their concerns on social media, which the law protects.'
  const maker = await browser.newPage()
  await maker.setContent(
    `<body style="font:11pt/1.45 Georgia,serif;width:420pt"><h2 style="font-size:18pt">Extent of the Freedom</h2>
     <p style="margin:0 0 8pt">${body}</p><p style="font-size:14pt;margin:0 0 8pt">${callout}</p>
     <p style="margin:0 0 8pt">${body}</p></body>`,
  )
  const file = await maker.pdf({ format: 'A4' })
  await maker.close()

  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
  await page.goto('/lessons/new')
  await page.getByLabel('Title', { exact: true }).fill(`Call-out ${Date.now()}`)
  await page.getByLabel('Choose material files').setInputFiles([{ name: 'callout.pdf', mimeType: 'application/pdf', buffer: file }])
  await expect(page.getByRole('list', { name: 'Files being added' }).getByText('Ready to save')).toBeVisible()
  await page.getByRole('button', { name: 'Create lesson with 1 file' }).click()
  await expect(page).toHaveURL(/\/lessons\/[^/]+$/)

  // The larger paragraph is one block, and the only part heading is the real one.
  await page.getByRole('button', { name: 'Read callout.pdf' }).click()
  const text = await page.getByRole('dialog', { name: 'callout.pdf' }).locator('.whitespace-pre-wrap').first().innerText()
  const blocks = text.split(/\n\s*\n/).map((block) => block.replace(/\s+/g, ' ').trim())
  expect(blocks).toContain(callout)
  await page.getByRole('dialog', { name: 'callout.pdf' }).getByRole('button', { name: 'Close' }).click()
  const parts = page.getByRole('region', { name: 'Study parts' }).getByRole('listitem')
  await expect(parts).toHaveCount(1)
  await expect(parts.first()).toContainText('Extent of the Freedom')
})

test('PDF words keep their letters together when the font changes inside a word', async ({ page, browser, browserName }, info) => {
  test.skip(browserName !== 'chromium' || info.project.name !== 'desktop', 'PDF printing needs desktop Chromium')

  // Each font change starts a new text item in the PDF, even in the middle of a word.
  const maker = await browser.newPage()
  await maker.setContent(
    `<body style="font:12pt Georgia,serif"><p>Information obtained i<b>f</b> not authorized is <i>in</i>admissible.
     Th<span style="font-family:Arial">e</span> law applies to every party.</p></body>`,
  )
  const file = await maker.pdf({ format: 'A4' })
  await maker.close()

  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
  await page.goto('/lessons/new')
  await page.getByLabel('Title', { exact: true }).fill(`Split words ${Date.now()}`)
  await page.getByLabel('Choose material files').setInputFiles([{ name: 'wiretap.pdf', mimeType: 'application/pdf', buffer: file }])
  await expect(page.getByRole('list', { name: 'Files being added' }).getByText('Ready to save')).toBeVisible()
  await page.getByRole('button', { name: 'Create lesson with 1 file' }).click()
  await expect(page).toHaveURL(/\/lessons\/[^/]+$/)

  await page.getByRole('button', { name: 'Read wiretap.pdf' }).click()
  const viewer = page.getByRole('dialog', { name: 'wiretap.pdf' })
  await expect(viewer).toContainText('Information obtained if not authorized is inadmissible. The law applies to every party.')
})

test('chapter files follow their numbers, and generating picks the right part after one moves', async ({ page }) => {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
  await page.goto('/lessons/new')
  await page.getByLabel('Title', { exact: true }).fill(`Ethics ${Date.now()}`)

  // Uploaded out of order: chapter 3 first.
  const chapter = (n: number) => ({ name: `CHAPTER-${n}-TOPIC.txt`, mimeType: 'text/plain', buffer: Buffer.from(`Chapter ${n} body text about ethics.`) })
  await page.getByLabel('Choose material files').setInputFiles([chapter(3), chapter(2)])
  await expect(page.getByRole('list', { name: 'Files being added' }).getByText('Ready to save')).toHaveCount(2)
  await page.getByRole('button', { name: 'Create lesson with 2 files' }).click()
  await expect(page).toHaveURL(/\/lessons\/(?!new$)[^/]+$/)
  const lessonId = new URL(page.url()).pathname.split('/').pop()!

  const parts = page.getByRole('region', { name: 'Study parts' }).getByRole('listitem')
  await expect(parts.nth(1)).toContainText('CHAPTER-3-TOPIC.txt')
  await expect(parts.nth(0)).toContainText('CHAPTER-2-TOPIC.txt')

  // Chapter 1 arrives from another tab while this page still shows chapter 3 as part 2.
  const status = await page.evaluate(async (id) => {
    const me = await (await fetch('/api/v1/auth/me')).json()
    const r = await fetch(`/api/v1/lessons/${id}/materials`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': me.csrfToken },
      body: JSON.stringify({ name: 'CHAPTER-1-TOPIC.txt', kind: 'text', sections: [{ label: 'Section 1', text: 'Chapter 1 body text.' }] }),
    })
    return r.status
  }, lessonId)
  expect(status).toBe(201)

  let sentPart: number | undefined
  await page.route('**/api/v1/lessons/*/generate', async (route) => {
    sentPart = route.request().postDataJSON().part
    await route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ error: { code: 'provider_unavailable', message: 'Stopped for the test.' } }) })
  })
  await page.getByRole('button', { name: 'Generate study pack for part 2' }).click()
  await expect.poll(() => sentPart).toBe(3) // chapter 3 is now part 3

  // Chapter 2 is removed in another tab; its stale row must not generate some other part.
  const chapter2 = parts.filter({ hasText: 'CHAPTER-2-TOPIC.txt' })
  await expect(chapter2).toHaveCount(1)
  const removed = await page.evaluate(async (id) => {
    const me = await (await fetch('/api/v1/auth/me')).json()
    const lesson = await (await fetch(`/api/v1/lessons/${id}`)).json()
    const material = lesson.materials.find((m: { name: string }) => m.name === 'CHAPTER-2-TOPIC.txt')
    const r = await fetch(`/api/v1/lessons/${id}/materials/${material.id}`, { method: 'DELETE', headers: { 'X-CSRF-Token': me.csrfToken } })
    return r.status
  }, lessonId)
  expect(removed).toBe(204)
  sentPart = undefined
  await chapter2.getByRole('button', { name: /Generate study pack/ }).click()
  await expect(page.getByText('This lesson changed. Reload the page and pick the part again.', { exact: false })).toBeVisible()
  expect(sentPart).toBeUndefined()

  await page.reload()
  await expect(parts.nth(0)).toContainText('CHAPTER-1-TOPIC.txt')
  await expect(parts.nth(1)).toContainText('CHAPTER-3-TOPIC.txt')
})
