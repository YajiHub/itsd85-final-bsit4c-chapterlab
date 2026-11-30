import { expect, test } from '@playwright/test'
import { readFileSync } from 'node:fs'

test('a deleted lesson leaves the dashboard at once', async ({ page }) => {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)

  // A lesson with a pack and an unfinished practice.
  const title = `Deleted lesson ${Date.now()}`
  await page.goto('/lessons/new')
  await page.getByLabel('Title', { exact: true }).fill(title)
  await page.getByLabel('Your notes (optional)', { exact: true }).fill(readFileSync('../backend/app/seed_data/demo_lesson.md', 'utf8'))
  await page.getByRole('button', { name: 'Create lesson', exact: true }).click()
  await expect(page).toHaveURL(/\/lessons\/(?!new$)[^/]+$/)
  const lessonUrl = page.url()
  await page.getByRole('button', { name: /Generate first study pack/ }).click()
  await expect(page.getByText('1 of 1 parts ready')).toBeVisible()
  await page.getByRole('link', { name: 'Study', exact: true }).click()
  await page.getByRole('button', { name: 'Practice', exact: true }).click()
  await page.getByRole('button', { name: 'Start practice', exact: true }).click()
  await expect(page.getByRole('radio')).toHaveCount(4)

  // The dashboard offers to resume it.
  const main = page.getByRole('main')
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Dashboard' }).click()
  await expect(main.getByText(title).first()).toBeVisible()

  // Delete the lesson, then come back through the app without reloading.
  await page.goto(lessonUrl)
  await page.getByRole('button', { name: 'Delete', exact: true }).click()
  await page.getByRole('button', { name: 'Delete lesson', exact: true }).click()
  await expect(page).toHaveURL(/\/lessons$/)
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Dashboard' }).click()
  await expect(page.getByRole('heading', { name: 'Recent practice' })).toBeVisible()
  await expect(main.getByText(title)).toHaveCount(0)
})
