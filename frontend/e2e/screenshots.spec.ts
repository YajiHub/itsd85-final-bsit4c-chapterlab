import { expect, test, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'

// Visual tour of every screen for design review. Run with SCREENSHOTS=1; skipped otherwise.
test.skip(!process.env.SCREENSHOTS, 'set SCREENSHOTS=1 to capture the visual tour')

const outDir = process.env.SCREENSHOT_DIR ?? 'test-results/screens'

async function shot(page: Page, name: string, project: string) {
  await page.waitForLoadState('networkidle')
  await page.screenshot({ path: `${outDir}/${project}-${name}.png`, fullPage: true })
}

test('visual tour', async ({ page }, info) => {
  const p = info.project.name
  await page.goto('/signin')
  await shot(page, '01-signin', p)
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
  await shot(page, '02-dashboard', p)

  await page.goto('/lessons')
  await shot(page, '03-lessons', p)
  await page.goto('/lessons/new')
  await shot(page, '04-lesson-new', p)
  const title = `Tour lesson ${Date.now()}`
  await page.getByLabel('Title', { exact: true }).fill(title)
  await page.getByLabel('Notes', { exact: true }).fill(readFileSync('../backend/app/seed_data/demo_lesson.md', 'utf8'))
  await page.getByLabel('Choose reference files').setInputFiles([
    { name: 'chapter-3.txt', mimeType: 'text/plain', buffer: Buffer.from('Rendering strategies.\n\nSSR renders on each request.') },
  ])
  await shot(page, '05-lesson-import', p)
  await page.getByRole('button', { name: 'Save lesson', exact: true }).click()
  await expect(page).toHaveURL(/\/lessons$/)
  await page.getByRole('button', { name: `Generate study pack from ${title}`, exact: true }).click()
  await expect(page).toHaveURL(/\/packs\/[^/]+$/)
  await shot(page, '06-pack-review', p)
  await page.getByRole('button', { name: 'Practice', exact: true }).click()
  await shot(page, '07-practice-start', p)
  await page.getByRole('button', { name: 'Start practice', exact: true }).click()
  await expect(page.getByRole('radio')).toHaveCount(4)
  await shot(page, '08-question', p)
  for (const [i, choice] of [1, 1, 2, 3, 1].entries()) {
    await page.getByRole('radio').nth(choice).check()
    await page.getByRole('button', { name: 'Check answer', exact: true }).click()
    if (i === 0) {
      await page.getByText('Show source passage', { exact: true }).click()
      await shot(page, '09-feedback', p)
    }
    if (i === 4) await page.getByRole('link', { name: 'View results', exact: true }).click()
    else await page.getByRole('button', { name: 'Next question', exact: true }).click()
  }
  await expect(page).toHaveURL(/\/attempts\/[^/]+$/)
  await shot(page, '10-results', p)
  await page.goto('/packs')
  await shot(page, '11-packs', p)
  const editLink = page.getByRole('link', { name: /^Edit/ }).first()
  if (await editLink.count()) {
    await editLink.click()
    await expect(page.getByText(/^Loading/)).toHaveCount(0)
    await shot(page, '12-pack-editor', p)
  }
  await page.goto('/')
  await shot(page, '13-dashboard-after', p)
  await page.goto('/does-not-exist')
  await shot(page, '14-not-found', p)
})
