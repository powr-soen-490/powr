// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// Client for the restaurant's own details (issue #186): its address, and the countries with
// their states or provinces. The vendor marketplace shows vendors that deliver to the address.

import { send, readDetail, SERVER_ERROR } from './client'

export interface Address {
  address_line1: string
  address_line2: string | null
  city: string
  region: string // state or province code, e.g. FL
  postal_code: string // standard form: 33431, or H3A 0G4 in Canada
  country: string // US or CA
}

export interface Restaurant {
  id: string
  name: string
  address: Address | null // null until the restaurant enters it
  // Whether the POS (Toast for now) is connected. Every member can read it, unlike the
  // owner-only Toast settings.
  pos_connected: boolean
}

export interface Region {
  code: string
  name: string
}

export interface Country {
  code: string
  name: string
  region_label: string // "State" or "Province or territory"
  postal_label: string // "ZIP code" or "Postal code"
  regions: Region[]
}

export class RestaurantApiError extends Error {
  status: number

  constructor(message: string, status = 0) {
    super(message)
    this.name = 'RestaurantApiError'
    this.status = status
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await send(method, path, body, (message) => new RestaurantApiError(message))
  if (!response.ok) {
    const detail = await readDetail(response)
    throw new RestaurantApiError(
      response.status >= 500 || !detail ? SERVER_ERROR : detail,
      response.status,
    )
  }
  return (await response.json()) as T
}

// Creates a restaurant owned by the signed-in user. The session doesn't switch to it on its own:
// call setCurrentRestaurant (api/auth) with its id.
export function createRestaurant(details: {
  name: string
  time_zone: string
  currency: string
}): Promise<Restaurant> {
  return request<Restaurant>('POST', '/api/restaurants', details)
}

export function getRestaurant(): Promise<Restaurant> {
  return request<Restaurant>('GET', '/api/restaurant')
}

// Replaces the whole address. The server returns it with the postal code and state in their
// standard form, or a 422 whose message starts with the field name ("postal_code: ...").
export function saveAddress(address: Address): Promise<Restaurant> {
  return request<Restaurant>('PUT', '/api/restaurant/address', address)
}

export function listCountries(): Promise<Country[]> {
  return request<Country[]>('GET', '/api/restaurant/countries')
}
