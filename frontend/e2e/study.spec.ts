import { expect, test, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'

async function signIn(page: Page) {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
}

test('sign in rejects incorrect credentials and accepts a valid account', async ({ page }) => {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('incorrect-password')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.getByRole('alert')).toBeVisible()
  await signIn(page)
})

test('save notes, generate a quiz, inspect its source, and retry a missed answer', async ({ page }, testInfo) => {
  await signIn(page)
  await page.goto('/lessons/new')
  const title = `Browser lesson ${Date.now()}`
  const notes = readFileSync('../backend/app/seed_data/demo_lesson.md', 'utf8')
  await page.getByLabel('Title', { exact: true }).fill(title)
  await page.getByLabel('Your notes (optional)', { exact: true }).fill(notes)
  await page.getByRole('button', { name: 'Create lesson', exact: true }).click()

  // The lesson page is the hub: progress, parts and the next step.
  await expect(page).toHaveURL(/\/lessons\/[^/]+$/)
  await expect(page.getByRole('heading', { name: title })).toBeVisible()
  await expect(page.getByText('0 of 1 parts ready')).toBeVisible()
  await page.getByRole('button', { name: /Generate first study pack/ }).click()
  await expect(page.getByText('1 of 1 parts ready')).toBeVisible()
  await expect(page.getByRole('status').filter({ hasText: 'Study pack ready' })).toBeVisible()

  // State survives a reload: the part still shows its pack.
  await page.reload()
  await expect(page.getByText('1 of 1 parts ready')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Regenerate part 1' })).toBeVisible()

  // The pack count lists every pack of the lesson, including earlier versions of a part.
  await page.getByRole('link', { name: '1 study pack', exact: true }).click()
  await expect(page).toHaveURL(/\/packs\?lessonId=[^&]+$/)
  await expect(page.getByRole('link', { name: title }).first()).toBeVisible()

  // The lessons list links into the lesson.
  await page.goto('/lessons')
  await page.getByRole('link', { name: title, exact: true }).click()
  await expect(page).toHaveURL(/\/lessons\/[^/]+$/)
  await page.getByRole('link', { name: 'Study', exact: true }).click()

  await expect(page).toHaveURL(/\/packs\/[^/]+$/)
  // Adaptive study sections render as tables after the concept guide.
  await expect(page.getByRole('heading', { name: 'When each rendering approach builds HTML' })).toBeVisible()
  if (testInfo.project.name === 'desktop')
    await expect(page.getByRole('columnheader', { name: 'Static generation' })).toBeVisible()
  await page.screenshot({ path: testInfo.outputPath('review.png'), fullPage: true })
  await page.getByRole('button', { name: 'Practice', exact: true }).click()
  await page.getByRole('button', { name: 'Start practice', exact: true }).click()
  const selectedChoices = [1, 1, 2, 3, 1]
  for (const [index, choice] of selectedChoices.entries()) {
    await expect(page.getByRole('radio')).toHaveCount(4)
    await page.getByRole('radio').nth(choice).check()
    await page.getByRole('button', { name: 'Check answer', exact: true }).click()
    await page.getByText('Show source passage', { exact: true }).click()
    await expect(page.locator('blockquote')).toBeVisible()
    // The stub's third question is a scenario: feedback says the reading supports the rule.
    if (index === 2)
      await expect(page.getByText('The reading supports the rule; the answer is worked out from it.')).toBeVisible()
    if (index === 0) await page.screenshot({ path: testInfo.outputPath('quiz-source.png'), fullPage: true })
    if (index === 4) await page.getByRole('link', { name: 'View results', exact: true }).click()
    else await page.getByRole('button', { name: 'Next question', exact: true }).click()
  }
  await expect(page).toHaveURL(/\/attempts\/[^/]+$/)
  await page.screenshot({ path: testInfo.outputPath('results.png'), fullPage: true })
  await page.getByRole('button', { name: 'Retry missed questions', exact: true }).click()
  await expect(page.getByRole('radio')).toHaveCount(4)
  await expect(page.getByText('When does static site generation prepare HTML?', { exact: true })).toBeVisible()
  await page.getByRole('radio').nth(0).check()
  await page.getByRole('button', { name: 'Check answer', exact: true }).click()
  await page.getByRole('link', { name: 'View results', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Retry missed questions', exact: true })).toHaveCount(0)
})

test('theme toggle switches to dark and remembers the choice', async ({ page }) => {
  await signIn(page)
  const html = page.locator('html')
  const wasDark = await html.evaluate((el) => el.classList.contains('dark'))
  await page.getByRole('button', { name: wasDark ? 'Switch to light theme' : 'Switch to dark theme' }).first().click()
  await expect(html).toHaveClass(wasDark ? /^(?!.*\bdark\b)/ : /\bdark\b/)
  await page.reload()
  await expect(html).toHaveClass(wasDark ? /^(?!.*\bdark\b)/ : /\bdark\b/)
})

test('a pack still arrives when the proxy cuts a long generate request off', async ({ page }) => {
  await signIn(page)
  await page.goto('/lessons/new')
  const notes = readFileSync('../backend/app/seed_data/demo_lesson.md', 'utf8')
  await page.getByLabel('Title', { exact: true }).fill(`Slow agent ${Date.now()}`)
  await page.getByLabel('Your notes (optional)', { exact: true }).fill(notes)
  await page.getByRole('button', { name: 'Create lesson', exact: true }).click()
  await expect(page).toHaveURL(/\/lessons\/[^/]+$/)

  // The server finishes and saves the pack, but Cloudflare gave up waiting after 100 seconds.
  await page.route('**/api/v1/lessons/*/generate', async (route) => {
    await route.fetch()
    await route.fulfill({ status: 524, contentType: 'text/html', body: '<html>A timeout occurred</html>' })
  })
  await page.getByRole('button', { name: /Generate first study pack/ }).click()
  await expect(page.getByRole('status').filter({ hasText: 'Study pack ready' })).toBeVisible()
  await expect(page.getByRole('status').filter({ hasText: 'Generation did not finish' })).toHaveCount(0)
})
