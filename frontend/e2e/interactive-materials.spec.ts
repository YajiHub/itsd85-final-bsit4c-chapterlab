import { expect, test, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'

async function signIn(page: Page) {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
}

async function createDemoLesson(page: Page, title: string) {
  await page.goto('/lessons/new')
  const notes = readFileSync('../backend/app/seed_data/demo_lesson.md', 'utf8')
  await page.getByLabel('Title', { exact: true }).fill(title)
  await page.getByLabel('Your notes (optional)', { exact: true }).fill(notes)
  await page.getByRole('button', { name: 'Create lesson', exact: true }).click()
  await expect(page).toHaveURL(/\/lessons\/[^/]+$/)
  await expect(page.getByRole('heading', { name: title })).toBeVisible()
}

test('asks a grounded question, completes matching pack with guide progress, and completes sequencing pack', async ({ page }) => {
  test.setTimeout(90_000)
  await signIn(page)

  // 1. Create a lesson with notes and ask a question in "Ask about this material"
  await createDemoLesson(page, `Interactive materials ${Date.now()}`)
  await expect(page.getByRole('heading', { name: 'Ask about this material' })).toBeVisible()
  await page.getByLabel('Question about this material', { exact: true }).fill('When does static site generation prepare HTML?')
  await page.getByRole('button', { name: 'Ask', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Grounded answer' })).toBeVisible()
  await expect(page.getByRole('heading', { name: /Verified citations/ })).toBeVisible()
  await expect(page.locator('blockquote').first()).toBeVisible()
  if (process.env.FINAL_DOCS_SCREENSHOTS && test.info().project.name === 'desktop') await page.screenshot({ path: '../docs/screens/desktop-light-material-qa.png', fullPage: true })

  // 2. Generate a Matching study pack, toggle a concept guide checkbox, and submit a matching answer
  await page.getByRole('checkbox', { name: 'Matching', exact: true }).check()
  await page.getByRole('checkbox', { name: 'Multiple choice', exact: true }).uncheck()
  await page.getByRole('button', { name: /Generate first study pack/ }).click()
  await expect(page.getByText('1 of 1 parts ready')).toBeVisible()
  await page.getByRole('link', { name: 'Study', exact: true }).first().click()
  await expect(page).toHaveURL(/\/packs\/[^/]+$/)

  // Verify export links exist and toggle concept guide progress checkbox
  await expect(page.getByRole('link', { name: 'Export PDF', exact: true })).toBeVisible()
  await expect(page.getByText(/^0 of \d+ concepts reviewed$/)).toBeVisible()
  const firstGuideCheckbox = page.locator('input[type="checkbox"][aria-label^="Mark "]').first()
  await firstGuideCheckbox.check()
  await expect(page.getByText(/^1 of \d+ concepts reviewed$/)).toBeVisible()

  // Start practice and complete a matching question
  await page.getByRole('button', { name: 'Practice', exact: true }).click()
  await page.getByRole('button', { name: 'Start practice', exact: true }).click()
  const matchSelects = page.locator('select[aria-label^="Match for "]')
  await expect(matchSelects.first()).toBeVisible()
  const pairCount = await matchSelects.count()
  expect(pairCount).toBeGreaterThan(0)
  for (let i = 0; i < pairCount; i++) {
    await matchSelects.nth(i).selectOption(String(i))
  }
  await page.getByRole('button', { name: 'Check answer', exact: true }).click()
  await expect(page.getByText('Correct pairs', { exact: true })).toBeVisible()
  await expect(page.getByText('Show source passage', { exact: true })).toBeVisible()

  // 3. Generate a Sequencing study pack, start practice, and submit an order
  await createDemoLesson(page, `Sequencing lesson ${Date.now()}`)
  await page.getByRole('checkbox', { name: 'Sequencing', exact: true }).check()
  await page.getByRole('checkbox', { name: 'Multiple choice', exact: true }).uncheck()
  await page.getByRole('button', { name: /Generate first study pack/ }).click()
  await expect(page.getByText('1 of 1 parts ready')).toBeVisible()
  await page.getByRole('link', { name: 'Study', exact: true }).first().click()
  await expect(page).toHaveURL(/\/packs\/[^/]+$/)

  await page.getByRole('button', { name: 'Practice', exact: true }).click()
  await page.getByRole('button', { name: 'Start practice', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Move step 1 down', exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Check answer', exact: true }).click()
  await expect(page.getByText('Correct order', { exact: true })).toBeVisible()
  await expect(page.getByText('Show source passage', { exact: true })).toBeVisible()
})
