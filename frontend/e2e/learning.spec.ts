import { expect, test } from '@playwright/test'
import { readFileSync } from 'node:fs'

test('a student uses the learning hub for mastery, flashcards, planner, and adaptive practice', async ({ page }) => {
  test.setTimeout(60_000)

  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)

  const title = `Learning hub lesson ${Date.now()}`
  await page.goto('/lessons/new')
  await page.getByLabel('Title', { exact: true }).fill(title)
  await page.getByLabel('Your notes (optional)', { exact: true }).fill(readFileSync('../backend/app/seed_data/demo_lesson.md', 'utf8'))
  await page.getByRole('button', { name: /Create lesson/ }).click()
  await page.getByRole('button', { name: /Generate first study pack/ }).click()
  await expect(page.getByText('1 of 1 parts ready')).toBeVisible()

  await page.goto('/learning')
  await expect(page.getByRole('heading', { name: 'Learning hub' })).toBeVisible()
  await expect(page.getByRole('tabpanel', { name: 'Mastery' }).getByRole('link', { name: title }).first()).toBeVisible()
  if (process.env.FINAL_DOCS_SCREENSHOTS && test.info().project.name === 'desktop') await page.screenshot({ path: '../docs/screens/desktop-light-learning-mastery.png', fullPage: true })

  await page.getByRole('tab', { name: 'Flashcards', exact: true }).click()
  await page.getByLabel('Flashcards lesson filter').selectOption({ label: title })
  await expect(page.getByText(/^1 of \d+$/)).toBeVisible()
  await page.getByRole('button', { name: 'Reveal answer', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Hide answer', exact: true })).toBeVisible()
  if (process.env.FINAL_DOCS_SCREENSHOTS && test.info().project.name === 'desktop') await page.screenshot({ path: '../docs/screens/desktop-light-learning-flashcards.png', fullPage: true })

  await page.getByRole('tab', { name: 'Study planner', exact: true }).click()
  await page.getByLabel('Lesson', { exact: true }).selectOption({ label: title })
  const futureDate = new Date(Date.now() + 10 * 24 * 60 * 60 * 1000).toISOString().slice(0, 10)
  await page.getByLabel('Target date', { exact: true }).fill(futureDate)
  await page.getByLabel('Daily goal', { exact: true }).fill('15')
  await page.getByRole('button', { name: 'Save plan', exact: true }).click()
  await expect(page.getByRole('tabpanel', { name: 'Study planner' }).getByText(new RegExp(`Target: ${futureDate}`)).first()).toBeVisible()

  await page.getByRole('tab', { name: 'Mastery', exact: true }).click()
  await page.getByRole('button', { name: 'Start adaptive practice', exact: true }).click()
  await expect(page).toHaveURL(/\/practice\/[0-9a-f-]+$/)
  await expect(page.getByText('Question 1 of', { exact: false }).first()).toBeVisible()
})
