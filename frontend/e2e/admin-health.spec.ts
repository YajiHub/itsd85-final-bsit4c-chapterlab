import { expect, test } from '@playwright/test'

test('administrator views system health, backup status, and AI provider status', async ({ page }) => {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-admin@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/admin$/)

  await page.getByRole('button', { name: 'System health', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'System health' })).toBeVisible()

  const serverSection = page.getByRole('region', { name: 'Server & database' })
  await expect(serverSection).toBeVisible()
  await expect(serverSection.getByText('Database', { exact: true })).toBeVisible()
  await expect(serverSection.getByText('Provider mode', { exact: true })).toBeVisible()

  const backupSection = page.getByRole('region', { name: 'Backup status' })
  await expect(backupSection).toBeVisible()
  await expect(backupSection.getByText(/^(Configured|Not configured)$/)).toBeVisible()
  await expect(backupSection.getByRole('button', { name: 'Run backup now', exact: true })).toBeVisible()

  const providersSection = page.getByRole('region', { name: 'AI providers (last 24 hours)' })
  await expect(providersSection).toBeVisible()
  await expect(providersSection.getByText('Laptop agent', { exact: true })).toBeVisible()
  for (const provider of ['agent', 'gemini', 'groq', 'openrouter']) {
    await expect(providersSection.getByRole('cell', { name: provider, exact: true })).toBeVisible()
  }
  if (process.env.FINAL_DOCS_SCREENSHOTS && test.info().project.name === 'desktop') await page.screenshot({ path: '../docs/screens/desktop-light-admin-health.png', fullPage: true })
})
