// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { appendFileSync, mkdirSync } from 'node:fs'
import { join } from 'node:path'
import { performance } from 'node:perf_hooks'
import { expect, test, type Page } from '@playwright/test'

const RUNS = 10
const DASHBOARD_P95_LIMIT_MS = 3000
const DASHBOARD_HEADING_TIMEOUT_MS = 30_000
const TOAST_IMPORT_P95_LIMIT_MS = 120_000
const IMPORT_TIMEOUT_MS = 10 * 60 * 1000
const APP_URL = process.env.STAGING_APP_URL
const EMAIL = process.env.STAGING_PERF_EMAIL
const PASSWORD = process.env.STAGING_PERF_PASSWORD

type ImportJob = {
  id: string
  status: 'running' | 'failed' | 'done'
  orders_imported: number
  items_imported: number
  error: string | null
}

type ScenarioResult = {
  scenario: string
  app_commit: string | null
  warmup_ms: number | null
  runs_ms: number[]
  p95_ms: number
  start_date?: string
  end_date?: string
  orders_imported?: number[]
  items_imported?: number[]
}

test('authenticated dashboard warm-load benchmark', async ({ page }) => {
  await login(page)
  const heading = page.getByRole('heading', { name: 'How POWR is doing' })
  await expect(heading).toBeVisible({ timeout: DASHBOARD_HEADING_TIMEOUT_MS })

  const durations: number[] = []
  for (let run = 0; run < RUNS; run += 1) {
    const started = performance.now()
    await page.goto('/app')
    await expect(heading).toBeVisible({ timeout: DASHBOARD_HEADING_TIMEOUT_MS })
    durations.push(Math.round(performance.now() - started))
  }

  const p95 = percentile95(durations)
  record({
    scenario: 'authenticated dashboard warm load',
    app_commit: process.env.STAGING_COMMIT ?? null,
    warmup_ms: warmupDuration(),
    runs_ms: durations,
    p95_ms: p95,
  })
  expect(p95, 'dashboard p95 must be at most 3 seconds').toBeLessThanOrEqual(
    DASHBOARD_P95_LIMIT_MS,
  )
})

test('30-day Toast sales import benchmark', async ({ page }) => {
  if (process.env.PERF_IMPORT_ENABLED !== 'yes') {
    throw new Error('The workflow must explicitly confirm a dedicated staging test restaurant.')
  }

  const { startDate, endDate } = importDateRange()
  await login(page)

  const durations: number[] = []
  const orders: number[] = []
  const items: number[] = []
  for (let run = 0; run < RUNS; run += 1) {
    const started = performance.now()
    const job = await startImport(page, startDate, endDate)
    const completed = await waitForImport(page, job.id)
    durations.push(Math.round(performance.now() - started))
    orders.push(completed.orders_imported)
    items.push(completed.items_imported)
  }

  const p95 = percentile95(durations)
  record({
    scenario: '30-day Toast sales import',
    app_commit: process.env.STAGING_COMMIT ?? null,
    warmup_ms: warmupDuration(),
    runs_ms: durations,
    p95_ms: p95,
    start_date: startDate,
    end_date: endDate,
    orders_imported: orders,
    items_imported: items,
  })
  expect(p95, '30-day Toast import p95 must be at most 120 seconds').toBeLessThanOrEqual(
    TOAST_IMPORT_P95_LIMIT_MS,
  )
})

async function login(page: Page): Promise<void> {
  if (!APP_URL || !EMAIL || !PASSWORD) {
    throw new Error('Staging URL and STAGING_PERF_EMAIL/STAGING_PERF_PASSWORD are required.')
  }
  await page.goto('/login')
  await page.getByLabel('Email').fill(EMAIL)
  await page.getByRole('textbox', { name: 'Password' }).fill(PASSWORD)
  await page.getByRole('button', { name: 'Log in', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'How POWR is doing' })).toBeVisible({
    timeout: DASHBOARD_HEADING_TIMEOUT_MS,
  })
}

function importDateRange(): { startDate: string; endDate: string } {
  const startDate = process.env.PERF_IMPORT_START_DATE
  const endDate = process.env.PERF_IMPORT_END_DATE
  if (!startDate || !endDate || !isDate(startDate) || !isDate(endDate)) {
    throw new Error('Set valid PERF_IMPORT_START_DATE and PERF_IMPORT_END_DATE values.')
  }
  const days = (Date.parse(`${endDate}T00:00:00Z`) - Date.parse(`${startDate}T00:00:00Z`))
    / 86_400_000 + 1
  if (days !== 30) {
    throw new Error('The Toast benchmark requires exactly 30 inclusive business days.')
  }
  return { startDate, endDate }
}

function isDate(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false
  const parsed = Date.parse(`${value}T00:00:00Z`)
  return Number.isFinite(parsed) && new Date(parsed).toISOString().slice(0, 10) === value
}

async function startImport(page: Page, startDate: string, endDate: string): Promise<ImportJob> {
  const response = await page.request.post(apiUrl('/api/pos/toast/imports'), {
    data: { start_date: startDate, end_date: endDate },
  })
  if (response.status() !== 202) {
    throw new Error(`Could not start Toast import (${response.status()}): ${await response.text()}`)
  }
  return await response.json() as ImportJob
}

async function waitForImport(page: Page, jobId: string): Promise<ImportJob> {
  const deadline = Date.now() + IMPORT_TIMEOUT_MS
  while (Date.now() < deadline) {
    const response = await page.request.get(apiUrl('/api/pos/toast/imports/latest'))
    if (!response.ok()) {
      throw new Error(`Could not read the latest import (${response.status()}).`)
    }
    const job = await response.json() as ImportJob | null
    if (job?.id === jobId && job.status === 'done') return job
    if (job?.id === jobId && job.status === 'failed') {
      throw new Error(`Toast import failed: ${job.error ?? 'no failure details'}`)
    }
    await page.waitForTimeout(2000)
  }
  throw new Error(`Toast import ${jobId} did not finish within 10 minutes.`)
}

function apiUrl(path: string): string {
  if (!APP_URL) throw new Error('STAGING_APP_URL must point to the staging frontend.')
  return new URL(path, APP_URL).toString()
}

function warmupDuration(): number | null {
  const duration = process.env.STAGING_WARMUP_MS
  return duration ? Number(duration) : null
}

function percentile95(values: number[]): number {
  const ordered = [...values].sort((left, right) => left - right)
  return ordered[Math.ceil(0.95 * ordered.length) - 1]
}

function record(result: ScenarioResult): void {
  const outputDir = test.info().project.outputDir
  mkdirSync(outputDir, { recursive: true })
  appendFileSync(join(outputDir, 'performance-results.jsonl'), `${JSON.stringify(result)}\n`)
  console.log(JSON.stringify(result))
}
