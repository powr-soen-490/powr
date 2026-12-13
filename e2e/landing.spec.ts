// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { test, expect } from '@playwright/test'

test('the landing page reads in English and French, and remembers the choice', async ({ page }) => {
  await page.goto('/')

  await expect(
    page.getByRole('heading', { level: 1, name: 'Stop food waste before it’s ordered.' }),
  ).toBeVisible()

  await page.getByRole('banner').getByRole('button', { name: 'FR' }).click()
  await expect(page.locator('html')).toHaveAttribute('lang', 'fr')

  await page.reload()
  await expect(page.locator('html')).toHaveAttribute('lang', 'fr')
  await page
    .getByRole('navigation', { name: 'Principal' })
    .getByRole('link', { name: 'À propos' })
    .click()
  await expect(page.locator('#about')).toBeInViewport()
})
