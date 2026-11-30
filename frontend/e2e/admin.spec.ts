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
  await expect(page.getByText('Generations today', { exact: true })).toBeVisible()
  await expect(page.getByText(/^\d+ of \d+$/)).toBeVisible()
  await expect(page.getByText('Laptop agent', { exact: true })).toBeVisible()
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

test('a failed generation lists the providers that were tried', async ({ page, browser }) => {
  // A student run that every provider fails: the stub cites the demo lesson, not these notes.
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
  const status = await page.evaluate(async () => {
    const me = await (await fetch('/api/v1/auth/me')).json()
    const headers = { 'Content-Type': 'application/json', 'X-CSRF-Token': me.csrfToken }
    const lesson = await (await fetch('/api/v1/lessons', { method: 'POST', headers, body: JSON.stringify({ title: `Tried ${Date.now()}`, notes: 'Offer and acceptance form a contract.' }) })).json()
    const r = await fetch(`/api/v1/lessons/${lesson.id}/generate`, { method: 'POST', headers, body: JSON.stringify({ part: 1 }) })
    return r.status
  })
  expect(status).toBe(502)

  const admin = await browser.newPage()
  await admin.goto('/signin')
  await admin.getByLabel('Email', { exact: true }).fill('browser-admin@example.com')
  await admin.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await admin.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(admin).toHaveURL(/\/admin$/)
  await admin.getByRole('button', { name: 'Generation activity', exact: true }).click()
  await expect(admin.getByText(/^Tried stub · stub \(invalid output: [a-z_]+/).first()).toBeVisible()
  await expect(admin.getByText(/^Part: Your notes/).first()).toBeVisible()
  await admin.close()
})
