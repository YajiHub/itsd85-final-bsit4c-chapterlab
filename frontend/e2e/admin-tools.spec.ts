import { expect, test, type Page } from '@playwright/test'

async function signIn(page: Page, email: string, password: string) {
  await page.goto('/signin')
  await page.getByLabel('Email', { exact: true }).fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
}

test('administrator creates an account, then sets a new password for it', async ({ browser }, info) => {
  const email = `made-${info.project.name}-${Date.now()}@example.com`
  const admin = await browser.newPage()
  await signIn(admin, 'browser-admin@example.com', 'browser-password-123')
  await expect(admin).toHaveURL(/\/admin$/)
  await admin.getByRole('button', { name: 'Accounts', exact: true }).click()

  await admin.getByRole('button', { name: 'New account' }).click()
  const form = admin.getByRole('form', { name: 'New account' })
  await form.getByLabel('Email').fill(email)
  await form.getByLabel('Temporary password').fill('first password 1')
  await form.getByRole('button', { name: 'Create' }).click()
  await expect(admin.getByRole('status')).toContainText(`Created ${email}`)

  await admin.getByLabel('Search records').fill(email)
  await admin.getByRole('button', { name: 'Search' }).click()
  const row = admin.getByRole('listitem').filter({ hasText: email })
  await row.getByRole('button', { name: 'Set password' }).click()
  await row.getByLabel(`New password for ${email}`).fill('second password 2')
  await row.getByRole('button', { name: 'Save' }).click()
  await expect(row.getByText('Password changed')).toBeVisible()

  const student = await browser.newPage()
  await signIn(student, email, 'second password 2')
  await expect(student).toHaveURL(/\/$/)
  await admin.close()
  await student.close()
})
