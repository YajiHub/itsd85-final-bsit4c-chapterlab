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
  if (process.env.ASSESSMENT_SCREENSHOTS && test.info().project.name === 'desktop') {
    while (await page.getByRole('button', { name: 'Dismiss message' }).count()) {
      await page.getByRole('button', { name: 'Dismiss message' }).first().click()
    }
    await page.setViewportSize({ width: 1280, height: 1000 })
    await page.screenshot({ path: '../docs/screens/desktop-light-assessment-config.png' })
  }
  await page.getByRole('link', { name: 'Study', exact: true }).first().click()
  await expect(page.getByText('10 questions', { exact: true }).first()).toBeVisible()
  await page.getByRole('button', { name: 'Practice', exact: true }).click()
  await page.getByRole('button', { name: 'Start practice', exact: true }).click()
  await expect(page.getByText('Question 1 of 10', { exact: false }).first()).toBeVisible()
})

test('a student generates and answers a true or false pack', async ({ page }) => {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
  await page.goto('/lessons/new')
  await page.getByLabel('Title', { exact: true }).fill('True and false assessment')
  await page.getByLabel('Your notes (optional)', { exact: true }).fill(readFileSync('../backend/app/seed_data/demo_lesson.md', 'utf8'))
  await page.getByRole('button', { name: /Create lesson/ }).click()
  await page.getByLabel('Question format').selectOption('true_false')
  await page.getByRole('button', { name: /Generate first study pack/ }).click()
  await expect(page.getByText('1 of 1 parts ready')).toBeVisible()
  await page.getByRole('link', { name: 'Study', exact: true }).first().click()
  await page.getByRole('button', { name: 'Practice', exact: true }).click()
  await page.getByRole('button', { name: 'Start practice', exact: true }).click()
  await expect(page.getByRole('radio')).toHaveCount(2)
  await page.getByRole('radio', { name: /True/ }).check()
  await page.getByRole('button', { name: 'Check answer' }).click()
  await expect(page.getByText('Correct.', { exact: true })).toBeVisible()
})

test('a student practises identification without seeing accepted answers early', async ({ page }) => {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
  await page.goto('/lessons/new')
  await page.getByLabel('Title', { exact: true }).fill('Identification assessment')
  await page.getByLabel('Your notes (optional)', { exact: true }).fill(readFileSync('../backend/app/seed_data/demo_lesson.md', 'utf8'))
  await page.getByRole('button', { name: /Create lesson/ }).click()
  await page.getByLabel('Question format').selectOption('identification')
  await page.getByRole('button', { name: /Generate first study pack/ }).click()
  await expect(page.getByText('1 of 1 parts ready')).toBeVisible()
  await page.getByRole('link', { name: 'Study', exact: true }).first().click()
  await page.getByRole('button', { name: 'Practice', exact: true }).click()
  await page.getByRole('button', { name: 'Start practice', exact: true }).click()
  await expect(page.getByRole('radio')).toHaveCount(0)
  await expect(page.getByText(/Accepted answers:/)).toHaveCount(0)
  await page.getByLabel('Your answer').fill('incorrect response')
  await page.getByRole('button', { name: 'Check answer' }).click()
  await expect(page.getByText(/Accepted answers:/)).toBeVisible()
  await page.getByText('Show source passage', { exact: true }).click()
  await expect(page.getByText('Open in the reading')).toBeVisible()
  if (process.env.ASSESSMENT_SCREENSHOTS && test.info().project.name === 'desktop') {
    while (await page.getByRole('button', { name: 'Dismiss message' }).count()) {
      await page.getByRole('button', { name: 'Dismiss message' }).first().click()
    }
    await page.setViewportSize({ width: 1280, height: 1000 })
    await page.screenshot({ path: '../docs/screens/desktop-light-identification-feedback.png' })
  }
})

test('a student creates a fresh mock exam from two lessons with no saved packs', async ({ page }) => {
  test.setTimeout(60_000)
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
  const suffix = Date.now()
  const titles = [`Fresh chapter A ${suffix}`, `Fresh chapter B ${suffix}`]
  for (const [index, title] of titles.entries()) {
    await page.goto('/lessons/new')
    await page.getByLabel('Title', { exact: true }).fill(title)
    await page.getByLabel('Your notes (optional)', { exact: true }).fill(index === 0 ? 'Alpha is the first symbol.' : 'Beta follows alpha.')
    await page.getByRole('button', { name: /Create lesson/ }).click()
    await expect(page.getByRole('heading', { name: title })).toBeVisible()
  }
  await page.goto('/practice')
  await page.getByLabel('Exam source').selectOption('fresh')
  for (const title of titles) await page.getByRole('checkbox', { name: new RegExp(title) }).check()
  await page.getByLabel('Questions', { exact: true }).selectOption('5')
  await page.getByLabel('Question format').selectOption('mixed')
  if (process.env.ASSESSMENT_SCREENSHOTS && test.info().project.name === 'desktop') {
    await page.setViewportSize({ width: 1280, height: 1000 })
    await page.screenshot({ path: '../docs/screens/desktop-light-fresh-exam-config.png' })
  }
  await page.getByRole('button', { name: 'Generate and start exam' }).click()
  await expect(page.getByRole('timer')).toBeVisible()
  await expect(page.getByText('Question 1 of 5', { exact: false }).first()).toBeVisible()
  await page.getByRole('radio').first().check()
  await page.getByRole('button', { name: 'Save answer' }).click()
  await expect(page.getByText('Answer saved.', { exact: false }).first()).toBeVisible()
  await expect(page.getByText('Show source passage', { exact: true })).toHaveCount(0)
})
