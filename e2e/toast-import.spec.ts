// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { expect, test } from '@playwright/test'
import { addRestaurantAndSkipSetup, newOwner, signUp, signedInAs } from './auth'

// The e2e backend runs with TOAST_USE_RECORDED_DATA (see playwright.config.ts), so Toast is the
// recorded week in backend/dev_data/toast_week: any client ID and secret are accepted.
const RECORDED_RESTAURANT = 'Recorded Toast week (Nov 9-15, 2026)'
// The recorded week, as backend/tests/integration/test_recorded_toast_mode.py counts it.
const WEEK_ORDERS = '367'
const WEEK_ITEMS = '743'

test('an owner connects Toast and imports a week of sales', async ({ page }) => {
  const owner = newOwner()
  await signUp(page, owner)
  // A new account adds its restaurant in the setup flow first.
  await addRestaurantAndSkipSetup(page)
  await expect(signedInAs(page, owner.email)).toBeVisible()

  await page.goto('/app/settings/pos')
  await expect(page.getByText('Not connected')).toBeVisible()
  await page.getByLabel('Client ID').fill('e2e-client')
  await page.getByLabel('Client secret').fill('e2e-secret')
  await page.getByRole('button', { name: 'Connect Toast' }).click()

  await expect(page.getByText('Linked to')).toContainText(RECORDED_RESTAURANT)
  await expect(page.getByRole('button', { name: 'Update connection' })).toBeVisible()
  // The saved secret is never shown again.
  await expect(page.getByLabel('Client secret')).toHaveValue('')

  await page.getByRole('link', { name: /Next: import your sales history/ }).click()
  await expect(page.getByRole('heading', { name: 'Import sales history' })).toBeVisible()
  await page.getByLabel('From').fill('2026-11-09')
  await page.getByLabel('To', { exact: true }).fill('2026-11-15')
  await page.getByRole('button', { name: 'Start import' }).click()

  // The page polls every 2 seconds until the background import finishes.
  const summary = page.getByRole('region', { name: 'Import summary' })
  await expect(summary).toBeVisible({ timeout: 30_000 })
  await expect(summary).toContainText('Import complete')
  await expect(summary).toContainText(`Orders imported${WEEK_ORDERS}`)
  await expect(summary).toContainText(`Items imported${WEEK_ITEMS}`)
  await expect(summary).toContainText('7 days')
})
