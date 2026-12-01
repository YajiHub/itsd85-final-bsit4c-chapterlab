import { expect, test } from '@playwright/test'
import { readFileSync } from 'node:fs'

test('a student builds and practises a larger study pack', async ({ page }) => {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
  await page.goto('/lessons/new')
  await page.getByLabel('Title', { exact: true }).fill('Configurable assessment')
  await page.getByLabel('Your notes (optional)', { exact: true }).fill(readFileSync('../backend/app/seed_data/demo_lesson.md', 'utf8'))
  await page.getByRole('button', { name: /Create lesson/ }).click()
  await page.getByLabel('Questions per pack').selectOption('10')
  await page.getByLabel('Difficulty').selectOption('advanced')
  await page.getByRole('button', { name: /Generate first study pack/ }).click()
  await expect(page.getByText('1 of 1 parts ready')).toBeVisible()
  await page.getByRole('link', { name: 'Study', exact: true }).first().click()
  await expect(page.getByText('10 questions', { exact: true }).first()).toBeVisible()
  await page.getByRole('button', { name: 'Practice', exact: true }).click()
  await page.getByRole('button', { name: 'Start practice', exact: true }).click()
  await expect(page.getByText('Question 1 of 10', { exact: false }).first()).toBeVisible()
})
