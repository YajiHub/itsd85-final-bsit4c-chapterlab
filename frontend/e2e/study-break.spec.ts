import { expect, test } from '@playwright/test'

test('a student plays Block Clear, Word Guess, and Word Forge on the Study break page', async ({ page }) => {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)

  await page.goto('/break')
  await expect(page.getByRole('heading', { name: 'Study break' })).toBeVisible()
  await expect(page.getByRole('timer')).toHaveText('25:00')
  await page.getByRole('button', { name: 'Break', exact: true }).first().click()
  await expect(page.getByRole('timer')).toHaveText('5:00')

  // 1. Block Clear: verify 8x8 board and piece tray render
  await expect(page.getByRole('button', { name: 'Row 1, Column 1' })).toBeVisible()
  await expect(page.getByRole('button', { name: /Piece 1/ })).toBeVisible()
  if (process.env.FINAL_DOCS_SCREENSHOTS && test.info().project.name === 'desktop') await page.screenshot({ path: '../docs/screens/desktop-light-study-break.png', fullPage: true })

  // 2. Word Guess: switch tab and enter a 5-letter guess via on-screen keyboard
  await page.getByRole('tab', { name: 'Word Guess', exact: true }).click()
  for (const ch of ['S', 'T', 'U', 'D', 'Y']) {
    await page.getByRole('button', { name: ch, exact: true }).click()
  }
  await page.getByRole('button', { name: 'Submit guess', exact: true }).click()
  await expect(page.getByRole('button', { name: 'New word', exact: true })).toBeVisible()

  // 3. Word Forge: switch tab and verify puzzle progress and hint/shuffle controls
  await page.getByRole('tab', { name: 'Word Forge', exact: true }).click()
  await expect(page.getByText(/Found \d+ of \d+ words/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Shuffle', exact: true })).toBeVisible()
})
