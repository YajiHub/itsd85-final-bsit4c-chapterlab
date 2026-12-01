import { expect, test, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'

// Visual tour of every screen for design review. Run with SCREENSHOTS=1; skipped otherwise.
test.skip(!process.env.SCREENSHOTS, 'set SCREENSHOTS=1 to capture the visual tour')

const outDir = process.env.SCREENSHOT_DIR ?? 'test-results/screens'

/**
 * Capture the current screen with the sticky sidebar. Lengthy pages show the first
 * portion so the printed figures remain readable.
 */
async function fullShot(page: Page, path: string) {
  const size = page.viewportSize()!
  const height = await page.evaluate(() => document.documentElement.scrollHeight)
  // Bound unusually long lists and editors so their printed screenshots remain legible.
  await page.setViewportSize({ width: size.width, height: Math.min(Math.max(size.height, height), Math.round(size.height * 1.6)) })
  await page.evaluate(() => window.scrollTo(0, 0))
  await page.screenshot({ path })
  await page.setViewportSize(size)
}

for (const theme of ['light', 'dark'] as const) {
  test(`visual tour (${theme})`, async ({ page }, info) => {
    const p = `${info.project.name}-${theme}`
    const shot = async (name: string) => {
      await page.waitForLoadState('networkidle')
      await expect(page.getByText(/^Loading/)).toHaveCount(0)
      await fullShot(page, `${outDir}/${p}-${name}.png`)
    }
    await page.addInitScript((t) => localStorage.setItem('chapterlab-theme', t), theme)

    await page.goto('/signin')
    await shot('01-signin')
    await page.getByRole('link', { name: 'Create an account' }).click()
    await expect(page.getByRole('heading', { name: 'Create your account' })).toBeVisible()
    await shot('01-signup')
    await page.goto('/signin')
    await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
    await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
    await page.getByRole('button', { name: 'Sign in', exact: true }).click()
    await expect(page).toHaveURL(/\/$/)
    await shot('02-dashboard')

    await page.goto('/lessons/new')
    await shot('03-lesson-new')
    // A readable title for the manual; .first() below copes with the other theme's copy.
    const title = 'Web rendering, week 3'
    await page.getByLabel('Title', { exact: true }).fill(title)
    await page.getByLabel('Your notes (optional)', { exact: true }).fill(readFileSync('../backend/app/seed_data/demo_lesson.md', 'utf8'))
    const long = Array.from({ length: 30 }, (_, i) => `Chapter ${i + 1}. ${'Rendering strategies trade freshness for speed. '.repeat(20)}`).join('\n\n')
    await page.getByLabel('Choose material files').setInputFiles([
      { name: 'rendering-chapter.txt', mimeType: 'text/plain', buffer: Buffer.from(long) },
    ])
    await expect(page.getByText('Ready to save')).toBeVisible()
    await shot('04-lesson-new-files')
    await page.getByRole('button', { name: /Create lesson/ }).click()
    await expect(page).toHaveURL(/\/lessons\/[^/]+$/)
    await expect(page.getByRole('heading', { name: /Study parts/ })).toBeVisible()
    await expect(page.getByText('Saving files…')).toHaveCount(0)
    await shot('05-lesson-page')
    await page.getByRole('button', { name: /Generate first study pack/ }).click()
    await expect(page.getByText(/^1 of \d+ parts ready/)).toBeVisible()
    await shot('06-lesson-progress')
    await page.getByRole('button', { name: 'Read rendering-chapter.txt' }).click()
    await expect(page.getByRole('dialog')).toBeVisible()
    await page.screenshot({ path: `${outDir}/${p}-07-reader.png` })
    await page.getByRole('dialog').getByRole('button', { name: 'Close' }).click()

    await page.goto('/lessons')
    await shot('08-lessons')
    await page.getByRole('link', { name: title, exact: true }).first().click()
    await page.getByRole('link', { name: 'Study', exact: true }).first().click()
    await expect(page).toHaveURL(/\/packs\/[^/]+$/)
    await expect(page.getByRole('heading', { name: 'Concept guide' })).toBeVisible()
    await shot('09-pack-review')
    await page.getByRole('button', { name: 'Practice', exact: true }).click()
    await page.getByRole('button', { name: 'Start practice', exact: true }).click()
    await expect(page.getByRole('radio')).toHaveCount(4)
    await shot('10-question')
    for (const [i, choice] of [1, 1, 2, 3, 1].entries()) {
      await page.getByRole('radio').nth(choice).check()
      await page.getByRole('button', { name: 'Check answer', exact: true }).click()
      if (i === 0) {
        await page.getByText('Show source passage', { exact: true }).click()
        await shot('11-feedback')
        if (theme === 'light' && info.project.name === 'desktop') {
          await page.getByText('Report a problem', { exact: true }).click()
          await page.getByRole('button', { name: 'Send report' }).click()
          await expect(page.getByRole('button', { name: 'Reported' })).toBeVisible()
        }
      }
      if (i === 4) await page.getByRole('link', { name: 'View results', exact: true }).click()
      else await page.getByRole('button', { name: 'Next question', exact: true }).click()
    }
    await expect(page).toHaveURL(/\/attempts\/[^/]+$/)
    await shot('12-results')
    await page.goto('/packs')
    await shot('13-packs')
    await page.getByRole('link', { name: /^Edit/ }).first().click()
    await shot('14-pack-editor')
    await page.goto('/')
    await shot('15-dashboard-after')
    await page.goto('/practice')
    await shot('16-practice-hub')
    await page.getByLabel('Questions', { exact: true }).selectOption('5')
    await page.getByRole('button', { name: 'Start exam' }).click()
    await expect(page.getByRole('timer')).toBeVisible()
    await page.getByRole('radio').nth(0).check()
    await page.getByRole('button', { name: 'Save answer' }).click()
    await expect(page.getByText('Answer saved.')).toBeVisible()
    await fullShot(page, `${outDir}/${p}-17-exam.png`)
    await page.goto('/search?q=rendering')
    await shot('18-search')
  })
}

test('visual tour (administrator)', async ({ page }, info) => {
  const p = `${info.project.name}-light`
  await page.addInitScript(() => localStorage.setItem('chapterlab-theme', 'light'))
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-admin@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/admin$/)
  const views = [
    ['19', 'Accounts'],
    ['20', 'Generation activity'],
    ['21', 'Reported issues'],
    ['22', 'Overview'],
    ['23', 'Request logs'],
  ] as const
  for (const [n, view] of views) {
    await page.getByRole('button', { name: view, exact: true }).click()
    await expect(page.getByRole('heading', { name: view })).toBeVisible()
    if (view === 'Reported issues') await expect(page.getByRole('button', { name: 'Mark resolved' }).first()).toBeVisible()
    await page.waitForLoadState('networkidle')
    await page.mouse.move(0, 0) // no leftover hover on the tab just clicked
    await fullShot(page, `${outDir}/${p}-${n}-admin-${view.split(' ')[0].toLowerCase()}.png`)
  }
})
