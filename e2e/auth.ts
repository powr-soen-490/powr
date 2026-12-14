// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { expect, type Page } from '@playwright/test'

// Meets the server password policy. Shared by every owner this file creates.
export const PASSWORD = 'Str0ng!Password'

export interface Owner {
  firstName: string
  lastName: string
  email: string
  password: string
}

// A new owner each call, so parallel tests never sign up the same email.
export function newOwner(): Owner {
  return {
    firstName: 'John',
    lastName: 'Doe',
    email: `owner-${crypto.randomUUID()}@example.com`,
    password: PASSWORD,
  }
}

// Sign-up creates only the account; the restaurant is added afterwards.
export async function signUp(page: Page, owner: Owner): Promise<void> {
  await page.goto('/signup')
  await page.getByLabel('First name').fill(owner.firstName)
  await page.getByLabel('Last name').fill(owner.lastName)
  await page.getByLabel('Work email').fill(owner.email)
  await page.getByRole('textbox', { name: 'Password' }).fill(owner.password)
  await page.getByRole('checkbox', { name: /End User License Agreement/ }).check()
  await page.getByRole('button', { name: 'Create account' }).click()
}

// A new account has no restaurant, so the setup flow asks for it first; then skip the rest of
// the setup to reach the dashboard.
export async function addRestaurantAndSkipSetup(page: Page, name = 'Mykonos Grill'): Promise<void> {
  await expect(page.getByRole('heading', { name: 'What’s your restaurant called?' })).toBeVisible()
  await page.getByLabel('Restaurant name').fill(name)
  await page.getByLabel('Time zone').selectOption('America/Toronto')
  await page.getByRole('button', { name: 'Add restaurant' }).click()
  await expect(page.getByRole('heading', { name: 'Connect Toast' })).toBeVisible()
  await page.getByRole('button', { name: 'Skip setup for now' }).click()
}

export async function logIn(page: Page, owner: Owner): Promise<void> {
  await page.goto('/login')
  await page.getByLabel('Email').fill(owner.email)
  await page.getByRole('textbox', { name: 'Password' }).fill(owner.password)
  await page.getByRole('button', { name: 'Log in', exact: true }).click()
}

// The sidebar asks first, so confirm in the dialog.
export async function logOut(page: Page): Promise<void> {
  await page.getByRole('button', { name: 'Log out', exact: true }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Log out', exact: true }).click()
}

export function signedInAs(page: Page, email: string) {
  return page.getByText(`Logged in as ${email}`)
}

export async function expectLoginScreen(page: Page): Promise<void> {
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByRole('heading', { name: 'Welcome back' })).toBeVisible()
}
