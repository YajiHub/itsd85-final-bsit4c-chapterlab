import { expect, test } from '@playwright/test'

test('import references, choose an excerpt, and keep existing notes', async ({ page }) => {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill('browser-student@example.com')
  await page.getByLabel('Password', { exact: true }).fill('browser-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
  await page.goto('/lessons/new')

  const title = `Reference import ${Date.now()}`
  await page.getByLabel('Title', { exact: true }).fill(title)
  const notes = page.getByLabel('Notes', { exact: true })
  await notes.fill('Original notes')
  await page.getByLabel('Choose reference files').setInputFiles([
    {
      name: 'chapter.txt',
      mimeType: 'text/plain',
      buffer: Buffer.from(`${'a'.repeat(2390)}\n\nSelected chapter material.`),
    },
    {
      name: 'reference.md',
      mimeType: 'text/markdown',
      buffer: Buffer.from('Additional reference material.'),
    },
  ])

  const chapter = page.getByRole('article').filter({ hasText: 'chapter.txt' })
  const reference = page.getByRole('article').filter({ hasText: 'reference.md' })
  await expect(chapter).toBeVisible()
  await expect(reference).toBeVisible()
  await chapter.getByLabel('From section', { exact: true }).selectOption('2')
  await expect(chapter.getByLabel('Selected excerpt from chapter.txt')).toHaveValue('Selected chapter material.')
  await chapter.getByRole('button', { name: 'Add to notes' }).click()
  await reference.getByRole('button', { name: 'Add to notes' }).click()
  const combined = 'Original notes\n\nSource: chapter.txt (section 2)\n\nSelected chapter material.\n\nSource: reference.md (section 1)\n\nAdditional reference material.'
  await expect(notes).toHaveValue(combined)

  // Adding a new reference must not truncate the existing lesson at its limit.
  await notes.fill('a'.repeat(5990))
  await expect(reference.getByRole('button', { name: 'Add to notes' })).toBeDisabled()
  await expect(notes).toHaveValue('a'.repeat(5990))
  await notes.fill(combined)

  await page.getByRole('button', { name: 'Save lesson', exact: true }).click()
  await expect(page).toHaveURL(/\/lessons$/)
  await page.getByRole('link', { name: `Edit ${title}` }).click()
  await expect(page.getByLabel('Notes', { exact: true })).toHaveValue(combined)
})
