import { expect, test, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'

const demo = readFileSync('../backend/app/seed_data/demo_lesson.md', 'utf8')

async function signIn(page: Page) {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
}

/** A lesson of three study parts (notes + two files) that the stub provider can generate. */
async function threePartLesson(page: Page, title: string) {
  await page.goto('/lessons/new')
  await page.getByLabel('Title', { exact: true }).fill(title)
  await page.getByLabel('Your notes (optional)', { exact: true }).fill(demo)
  await page.getByLabel('Choose material files').setInputFiles([
    { name: 'rendering-a.txt', mimeType: 'text/plain', buffer: Buffer.from(demo) },
    { name: 'rendering-b.txt', mimeType: 'text/plain', buffer: Buffer.from(demo) },
  ])
  await expect(page.getByText('Ready to save')).toHaveCount(2)
  await page.getByRole('button', { name: 'Create lesson with 2 files' }).click()
  await expect(page).toHaveURL(/\/lessons\/[^/?]+$/)
  await expect(page.getByText('0 of 3 parts ready')).toBeVisible()
}

test('generate all parts, take an exam, search, and open a passage in the reading', async ({ page }) => {
  await signIn(page)
  const title = `Exam lesson ${Date.now()}`
  await threePartLesson(page, title)

  // Generate all: one click, one summary message, and the state survives leaving the page.
  await page.getByRole('button', { name: 'Generate all 3 parts' }).click()
  await expect(page.getByText(/Generating all parts: \d of 3 done/)).toBeVisible()
  await expect(page.getByRole('status').filter({ hasText: 'All study parts ready' })).toBeVisible({ timeout: 30_000 })
  await expect(page.getByText('3 of 3 parts ready')).toBeVisible()

  // Exam from the lesson page shortcut, with the lesson preselected.
  await page.getByRole('link', { name: 'Take an exam' }).click()
  await expect(page).toHaveURL(/\/practice\?lesson=/)
  await expect(page.getByRole('checkbox', { name: new RegExp(title) })).toBeChecked()
  await page.getByLabel('Questions', { exact: true }).selectOption('5')
  await page.getByLabel('Time limit', { exact: true }).selectOption('10')
  await page.getByRole('button', { name: 'Start exam' }).click()
  await expect(page).toHaveURL(/\/practice\/[^/]+$/)
  await expect(page.getByRole('timer')).toBeVisible()

  // Answers are saved without grading; questions can be skipped.
  await page.getByRole('radio').nth(1).check()
  await page.getByRole('button', { name: 'Save answer' }).click()
  await expect(page.getByText('Answer saved.')).toBeVisible()
  await expect(page.getByText(/Correct|Not quite/)).toHaveCount(0)
  await page.getByRole('button', { name: 'Next question' }).click()
  await expect(page.getByRole('button', { name: 'Skip for now' })).toBeVisible()
  await page.getByRole('button', { name: 'Submit exam' }).first().click()
  const dialog = page.getByRole('dialog', { name: 'Submit your exam?' })
  await expect(dialog.getByText(/4 unanswered questions count as missed/)).toBeVisible()
  await dialog.getByRole('button', { name: 'Submit exam' }).click()

  await expect(page).toHaveURL(/\/attempts\/[^/]+$/)
  await expect(page.getByText('Exam submitted')).toBeVisible()
  await expect(page.getByText(/[01] \/ 5 correct/)).toBeVisible()

  // Cite-back: a source passage opens the reading with the quote highlighted.
  await page.getByText('Show source passage').first().click()
  await page.getByRole('link', { name: /Open in the reading/ }).first().click()
  await expect(page).toHaveURL(/\/lessons\/[^/]+\?read=/)
  const reader = page.getByRole('dialog')
  await expect(reader).toBeVisible()
  await expect(reader.locator('mark').first()).toBeVisible()
  await reader.getByRole('button', { name: 'Close' }).click()
  await expect(page).toHaveURL(/\/lessons\/[^/?]+$/)

  // Missed exam questions are now scheduled for spaced review.
  await page.goto('/practice')
  await expect(page.getByRole('heading', { name: 'Spaced review' })).toBeVisible()
  await expect(page.getByText('All caught up')).toBeVisible()
  await expect(page.getByText(/^Next review:/)).toBeVisible()

  // Search across every lesson, then jump to the matching page.
  await page.getByRole('link', { name: 'Search' }).first().click()
  await page.getByLabel('Search your materials').fill('hydration')
  await page.getByRole('button', { name: 'Search', exact: true }).click()
  await expect(page).toHaveURL(/\/search\?q=hydration/)
  const group = page.getByRole('region', { name: title })
  await expect(group.getByRole('link', { name: /rendering-a\.txt · Section 1/ })).toBeVisible()
  await expect(group.getByRole('link', { name: /Your notes · Paragraph/ }).first()).toBeVisible()
  await group.getByRole('link', { name: /rendering-b\.txt · Section 1/ }).click()
  const result = page.getByRole('dialog', { name: 'rendering-b.txt' })
  await expect(result.getByText(/Showing Section 1/)).toBeVisible()
  await expect(result.locator('mark', { hasText: /hydration/i }).first()).toBeVisible()
})

test('search explains when nothing matches', async ({ page }) => {
  await signIn(page)
  await page.goto('/search?q=zzqxv')
  await expect(page.getByText('No matches for "zzqxv"')).toBeVisible()
  // The page says what search covers, so an empty result is not a mystery.
  await expect(page.getByText('It does not search study packs, quiz questions or the web.')).toBeVisible()
  await expect(page.getByText(/It looks for these exact words/)).toBeVisible()
})
