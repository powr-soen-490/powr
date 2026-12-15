// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { readDetail, send, SERVER_ERROR } from './client'

export interface ForecastSchedule {
  frequency: 'daily' | 'weekly'
  start_day: number
}

export interface ForecastPoint {
  item_id: string
  item_name: string
  business_date: string
  p10: string
  p50: string
  p90: string
  low_confidence: boolean
  holiday: string | null
}

export interface LatestForecast {
  run_id: string
  finished_at: string
  training_end: string
  forecasts: ForecastPoint[]
  low_confidence: boolean // the run did not beat "same as last week" in its backtest
}

export class ForecastApiError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'ForecastApiError'
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await send(method, path, body, (message) => new ForecastApiError(message))
  if (!response.ok) {
    const detail = await readDetail(response)
    throw new ForecastApiError(response.status >= 500 || !detail ? SERVER_ERROR : detail)
  }
  return (await response.json()) as T
}

export function getForecastSchedule(): Promise<ForecastSchedule> {
  return request('GET', '/api/forecast/schedule')
}

export function saveForecastSchedule(schedule: ForecastSchedule): Promise<ForecastSchedule> {
  return request('PUT', '/api/forecast/schedule', schedule)
}

export function getLatestForecast(): Promise<LatestForecast | null> {
  return request('GET', '/api/forecast/latest')
}
