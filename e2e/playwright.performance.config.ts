// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { defineConfig, devices } from '@playwright/test'

const baseURL = process.env.STAGING_APP_URL

if (!baseURL) {
  throw new Error('STAGING_APP_URL must point to the staging frontend.')
}

export default defineConfig({
  testDir: '.',
  testMatch: 'performance.spec.ts',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: 'list',
  timeout: 60 * 60 * 1000,
  use: {
    baseURL,
    ...devices['Desktop Chrome'],
    trace: 'retain-on-failure',
  },
})
