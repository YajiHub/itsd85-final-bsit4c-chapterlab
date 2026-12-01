import { expect, test, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'

const NOTES = readFileSync('../backend/app/seed_data/demo_lesson.md', 'utf8')

async function signIn(page: Page) {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
}

/** A lesson with one generated pack; returns the lesson title. */
async function lessonWithPack(page: Page) {
  const title = `Back links ${Date.now()}`
  await page.goto('/lessons/new')
  await page.getByLabel('Title', { exact: true }).fill(title)
  await page.getByLabel('Your notes (optional)', { exact: true }).fill(NOTES)
  await page.getByRole('button', { name: 'Create lesson', exact: true }).click()
  await expect(page).toHaveURL(/\/lessons\/(?!new$)[^/]+$/)
  await page.getByRole('button', { name: /Generate first study pack/ }).click()
  await expect(page.getByText('1 of 1 parts ready')).toBeVisible()
  return title
}

const back = (page: Page) => page.getByRole('link', { name: /^Back to / })

test('back links return to the page you came from, not a fixed list', async ({ page }) => {
  await signIn(page)
  const title = await lessonWithPack(page)

  await page.goto('/lessons')
  await page.getByRole('link', { name: title }).first().click()
  await expect(page).toHaveURL(/\/lessons\/[^/]+$/)
  const lessonUrl = page.url()

  await page.getByRole('link', { name: 'Study', exact: true }).click()
  await expect(page).toHaveURL(/\/packs\/[^/]+$/)
  // Switching tabs on the pack is not a page to go back to.
  await page.getByRole('navigation', { name: 'Study sections' }).getByRole('button', { name: 'Practice' }).click()
  await expect(back(page)).toHaveAccessibleName('Back to lesson')
  await back(page).click()
  await expect(page).toHaveURL(lessonUrl)

  await expect(back(page)).toHaveAccessibleName('Back to lessons')
  await back(page).click()
  await expect(page).toHaveURL(/\/lessons$/)
})

test('a page opened directly falls back to its parent list', async ({ page }) => {
  await signIn(page)
  await lessonWithPack(page)
  await page.getByRole('link', { name: 'Study', exact: true }).click()
  await expect(page).toHaveURL(/\/packs\/[^/]+$/)
  const packUrl = page.url()

  await page.goto(packUrl)
  await expect(back(page)).toHaveAccessibleName('Back to study packs')
  await back(page).click()
  await expect(page).toHaveURL(/\/packs$/)
})

test('a lesson reached from search goes back to search', async ({ page }) => {
  await signIn(page)
  await lessonWithPack(page)
  await page.goto('/search')
  await page.getByRole('searchbox').first().fill('hydration')
  await page.keyboard.press('Enter')
  await page.getByRole('main').getByRole('link', { name: /^Back links / }).first().click()
  await expect(page).toHaveURL(/\/lessons\/[^/]+$/)
  await expect(back(page)).toHaveAccessibleName('Back to search')
  await back(page).click()
  await expect(page).toHaveURL(/\/search/)
})
