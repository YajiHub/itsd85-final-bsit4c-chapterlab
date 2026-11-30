import { expect, test, type Page } from '@playwright/test'

const ALLOWED = 'Consent and data minimisation in campus information systems'
const BLOCKED = 'A survey of privacy notices in student portals'

async function signIn(page: Page) {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
}

async function newLesson(page: Page, title: string, notes = '') {
  await page.goto('/lessons/new')
  await page.getByLabel('Title', { exact: true }).fill(title)
  if (notes) await page.getByLabel('Your notes (optional)', { exact: true }).fill(notes)
  await page.getByRole('button', { name: 'Create lesson', exact: true }).click()
  await expect(page).toHaveURL(/\/lessons\/(?!new$)[^/]+$/)
}

test('a student with only a topic finds a source, adds it and studies it with credit', async ({ page }) => {
  await signIn(page)
  const title = `Data privacy ${Date.now()}`
  await newLesson(page, title)

  const finder = page.getByRole('region', { name: 'Find sources' })
  await expect(finder.getByText('Not Wikipedia, not the open web.', { exact: false })).toBeVisible()
  await expect(finder.getByLabel('Search for sources')).toHaveValue(title)
  await finder.getByRole('button', { name: 'Search', exact: true }).click()

  const allowed = finder.getByRole('listitem').filter({ hasText: ALLOWED })
  await expect(allowed.getByText('CC BY', { exact: true })).toBeVisible()
  await expect(allowed.getByText('Full text available')).toBeVisible()
  await allowed.getByRole('button', { name: `Add ${ALLOWED} to lesson` }).click()
  await expect(allowed.getByRole('button', { name: 'Added', exact: true })).toBeDisabled()

  const materials = page.getByRole('region', { name: 'Materials' })
  const item = materials.getByRole('listitem').filter({ hasText: ALLOWED })
  await expect(item.getByText('Imported source')).toBeVisible()
  await expect(item.getByRole('link', { name: 'Open original' })).toHaveAttribute('href', 'https://core.ac.uk/outputs/100000001')

  await page.getByRole('button', { name: /Generate first study pack/ }).click()
  await expect(page.getByText('1 of 1 parts ready')).toBeVisible()
  await page.getByRole('link', { name: 'Study', exact: true }).click()
  await expect(page).toHaveURL(/\/packs\/[^/]+$/)
  await expect(page.getByRole('navigation', { name: 'Study sections' })).toBeVisible()
  const credit = page.getByRole('main').getByRole('note', { name: 'Source credit' })
  await expect(credit).toContainText('Reyes, Ana; Tan, Marco')
  await expect(credit).toContainText('CC BY')
})

test('sources extend a lesson that already has notes', async ({ page }) => {
  await signIn(page)
  await newLesson(page, `Privacy notes ${Date.now()}`, 'Personal data is any information about an identifiable person.')

  const finder = page.getByRole('region', { name: 'Find sources' })
  await finder.getByRole('button', { name: 'Show', exact: true }).click()
  await finder.getByLabel('Search for sources').fill('data minimisation')
  await finder.getByRole('button', { name: 'Search', exact: true }).click()
  await finder.getByRole('button', { name: `Add ${ALLOWED} to lesson` }).click()

  const parts = page.getByRole('region', { name: 'Study parts' }).getByRole('listitem')
  await expect(parts).toHaveCount(2)
  await expect(parts.first()).toContainText('Your notes')
  await expect(parts.nth(1)).toContainText(ALLOWED)
})

test('a source whose licence does not allow reuse cannot be added', async ({ page }) => {
  await signIn(page)
  await newLesson(page, `Blocked ${Date.now()}`)
  const finder = page.getByRole('region', { name: 'Find sources' })
  await finder.getByRole('button', { name: 'Search', exact: true }).click()
  const blocked = finder.getByRole('listitem').filter({ hasText: BLOCKED })
  await expect(blocked.getByText("Can't be added: its licence doesn't allow reuse.")).toBeVisible()
  await expect(blocked.getByRole('button')).toHaveCount(0)
  await expect(blocked.getByRole('link', { name: 'Open link' })).toBeVisible()
  const textless = finder.getByRole('listitem').filter({ hasText: 'Retention schedules for school records' })
  await expect(textless.getByText("Can't be added: no full text is available.")).toBeVisible()
})

test('after a failed search, pressing Search again retries the same words', async ({ page }) => {
  await signIn(page)
  await newLesson(page, `Retry ${Date.now()}`)
  let calls = 0
  await page.route('**/sources/search?**', (route) => {
    calls += 1
    if (calls === 1) {
      return route.fulfill({
        status: 503,
        contentType: 'application/json',
        body: JSON.stringify({ error: { code: 'provider_unavailable', message: 'Source search is not available right now. Try again later.' } }),
      })
    }
    return route.continue()
  })
  const finder = page.getByRole('region', { name: 'Find sources' })
  await finder.getByRole('button', { name: 'Search', exact: true }).click()
  await expect(finder.getByRole('alert')).toContainText('not available right now')
  await finder.getByRole('button', { name: 'Search', exact: true }).click()
  await expect(finder.getByRole('listitem').filter({ hasText: ALLOWED })).toBeVisible()
  expect(calls).toBe(2)
})
