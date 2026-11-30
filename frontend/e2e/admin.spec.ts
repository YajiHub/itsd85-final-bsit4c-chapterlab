import { expect, test } from '@playwright/test'

test('administrator sees the overview charts and filters request logs', async ({ page }) => {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-admin@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/admin$/)

  // Overview opens first, with totals and a chart per question an administrator asks.
  await expect(page.getByRole('heading', { name: 'Overview' })).toBeVisible()
  await expect(page.getByText('Students', { exact: true })).toBeVisible()
  for (const chart of ['Study pack generations', 'Student activity', 'API requests', 'Errors and rate limits']) {
    await expect(page.getByRole('region', { name: chart })).toBeVisible()
  }
  await page.getByLabel('Period').selectOption('7')
  const requests = page.getByRole('region', { name: 'API requests' })
  await expect(requests.getByRole('button', { name: /: Requests \d+$/ })).toHaveCount(7)
  await requests.getByText('Show as table').click()
  await expect(requests.getByRole('row')).toHaveCount(8)

  // Request logs show the sign in this test just made, by route template.
  await page.getByRole('button', { name: 'Request logs', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Request logs' })).toBeVisible()
  await page.getByLabel('Search route or email').fill('auth/login')
  await page.getByRole('button', { name: 'Search', exact: true }).click()
  await expect(page.getByText('/api/v1/auth/login').first()).toBeVisible()
  await page.getByLabel('Response type').selectOption('server_error')
  await expect(page.getByText('No matching requests.')).toBeVisible()
})
