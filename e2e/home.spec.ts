// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { test, expect } from '@playwright/test';

test('signed-out visitors to the dashboard are sent to the login page', async ({ page }) => {
  await page.goto('/app');

  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole('heading', { name: 'Welcome back' })).toBeVisible();
});

test('signed-out visitors on an old dashboard link are sent to the login page', async ({ page }) => {
  await page.goto('/settings/pos');

  await expect(page).toHaveURL(/\/login$/);
});
