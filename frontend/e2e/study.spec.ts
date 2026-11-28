import { expect, test, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'

async function signIn(page: Page) {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
}

test('sign in rejects incorrect credentials and accepts a valid account', async ({ page }) => {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('incorrect-password')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.getByRole('alert')).toBeVisible()
  await signIn(page)
})

test('save notes, generate a quiz, inspect its source, and retry a missed answer', async ({ page }, testInfo) => {
  await signIn(page)
  await page.goto('/lessons/new')
  const title = `Browser lesson ${Date.now()}`
  const notes = readFileSync('../backend/app/seed_data/demo_lesson.md', 'utf8')
  await page.getByLabel('Title', { exact: true }).fill(title)
  await page.getByLabel('Notes', { exact: true }).fill(notes)
  await page.getByRole('button', { name: 'Save lesson', exact: true }).click()
  await expect(page).toHaveURL(/\/lessons$/)
  await page.getByRole('button', { name: `Generate study pack from ${title}`, exact: true }).click()
  await expect(page).toHaveURL(/\/packs\/[^/]+$/)
  await page.screenshot({ path: testInfo.outputPath('review.png'), fullPage: true })
  await page.getByRole('button', { name: 'Practice', exact: true }).click()
  await page.getByRole('button', { name: 'Start practice', exact: true }).click()
  const selectedChoices = [1, 1, 2, 3, 1]
  for (const [index, choice] of selectedChoices.entries()) {
    await expect(page.getByRole('radio')).toHaveCount(4)
    await page.getByRole('radio').nth(choice).check()
    await page.getByRole('button', { name: 'Check answer', exact: true }).click()
    await page.getByText('Show source passage', { exact: true }).click()
    await expect(page.locator('blockquote')).toBeVisible()
    if (index === 0) await page.screenshot({ path: testInfo.outputPath('quiz-source.png'), fullPage: true })
    if (index === 4) await page.getByRole('link', { name: 'View results', exact: true }).click()
    else await page.getByRole('button', { name: 'Next question', exact: true }).click()
  }
  await expect(page).toHaveURL(/\/attempts\/[^/]+$/)
  await page.screenshot({ path: testInfo.outputPath('results.png'), fullPage: true })
  await page.getByRole('button', { name: 'Retry missed questions', exact: true }).click()
  await expect(page.getByRole('radio')).toHaveCount(4)
  await expect(page.getByText('When does static site generation prepare HTML?', { exact: true })).toBeVisible()
  await page.getByRole('radio').nth(0).check()
  await page.getByRole('button', { name: 'Check answer', exact: true }).click()
  await page.getByRole('link', { name: 'View results', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Retry missed questions', exact: true })).toHaveCount(0)
})
