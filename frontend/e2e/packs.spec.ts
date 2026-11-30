import { expect, test, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'

async function lessonWithPack(page: Page, title: string) {
  await page.goto('/lessons/new')
  await page.getByLabel('Title', { exact: true }).fill(title)
  await page.getByLabel('Your notes (optional)', { exact: true }).fill(readFileSync('../backend/app/seed_data/demo_lesson.md', 'utf8'))
  await page.getByRole('button', { name: 'Create lesson', exact: true }).click()
  await expect(page).toHaveURL(/\/lessons\/(?!new$)[^/]+$/)
  await page.getByRole('button', { name: /Generate first study pack/ }).click()
  await expect(page.getByText('1 of 1 parts ready')).toBeVisible()
}

test('study packs are grouped by lesson and can be narrowed to one lesson', async ({ page }, testInfo) => {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
  const stamp = Date.now()
  const first = `Group A ${stamp}`
  const second = `Group B ${stamp}`
  await lessonWithPack(page, first)
  await lessonWithPack(page, second)

  await page.goto('/packs')
  // Each lesson gets its own group, headed by the lesson title.
  const groupA = page.getByRole('region', { name: first })
  const groupB = page.getByRole('region', { name: second })
  await expect(groupA).toBeVisible()
  await expect(groupB).toBeVisible()
  await expect(groupA.getByRole('listitem')).toHaveCount(1)
  await page.screenshot({ path: testInfo.outputPath('packs-grouped.png') })

  // The lesson filter shows only that lesson's packs.
  await page.getByLabel('Lesson', { exact: true }).selectOption({ label: `${first} (1)` })
  await expect(page).toHaveURL(/lessonId=/)
  await expect(groupA).toBeVisible()
  await expect(groupB).toHaveCount(0)
  await page.getByLabel('Lesson', { exact: true }).selectOption({ label: 'All lessons' })
  await expect(groupB).toBeVisible()
})

test('a study pack shows its concepts and tables as a mind map', async ({ page }, testInfo) => {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
  const title = `Map ${Date.now()}`
  await lessonWithPack(page, title)
  await page.getByRole('link', { name: 'Study', exact: true }).click()
  await page.getByRole('button', { name: 'Map', exact: true }).click()
  await expect(page).toHaveURL(/tab=map/)

  const map = page.getByRole('region', { name: 'Mind map' })
  await expect(map.getByRole('heading', { name: 'Key concepts' })).toBeVisible()
  await expect(map.getByText('Hydration', { exact: true })).toBeVisible()
  const table = map.getByRole('group', { name: 'When each rendering approach builds HTML' })
  await expect(table).toBeVisible()
  // Step tables read as "1. What happens" rather than a bare number.
  await expect(map.getByRole('group', { name: 'How a server-rendered page becomes interactive' }).getByText(/^1\. /)).toBeVisible()

  // A leaf opens to the rest of its row.
  await table.getByText('HTML is built', { exact: true }).click()
  await expect(table.getByText('When a request arrives')).toBeVisible()
  await page.screenshot({ path: testInfo.outputPath('mind-map.png'), fullPage: true })
})
