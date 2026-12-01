// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// Client for the vendor marketplace (issue #186): vendors that deliver to the restaurant, and
// price comparisons per kg, L or each. Money and quantities arrive as decimal strings.

import { readDetail, send, SERVER_ERROR } from './client'
import type { ApiVendor, ApiVendorItem } from './vendors'

export type UnitKind = 'mass' | 'volume' | 'count'

export interface MarketplaceProduct {
  id: string
  ingredient_name: string
  product_name: string
  kind: UnitKind
  unit: string // kg, L or each
  pack_description: string
  pack_size_base_unit: string
  price_per_pack: string
  price_per_unit: string
  price_source: string
  price_updated_at: string
  is_stale: boolean
}

export interface MarketplaceVendor {
  id: string
  name: string
  description: string | null
  contact_email: string | null
  contact_phone: string | null
  city: string
  region: string
  delivery_weekdays: number[] // 0 = Monday ... 6 = Sunday
  order_minimum_amount: string | null
  my_vendor_id: string | null // set when the restaurant already added this vendor
  products: MarketplaceProduct[]
}

export interface VendorSummary {
  id: string
  name: string
  city: string
  delivery_weekdays: number[]
  order_minimum_amount: string | null
  my_vendor_id: string | null
}

// One row of the comparison: a vendor's quote, or a reference price (e.g. USDA) that no vendor
// sells at. A reference price is a range, so it also has the high prices.
export interface PriceComparison {
  type: 'quote' | 'reference'
  id: string
  ingredient_name: string
  product_name: string
  kind: UnitKind
  unit: string
  pack_description: string
  pack_size_base_unit: string
  price_per_pack: string
  price_per_pack_high: string | null
  price_per_unit: string
  price_per_unit_high: string | null
  source: string
  price_updated_at: string
  is_stale: boolean
  vendor: VendorSummary | null // null for a reference price
  market_name: string | null // only for a reference price
}

export class MarketplaceApiError extends Error {
  status: number

  constructor(message: string, status = 0) {
    super(message)
    this.name = 'MarketplaceApiError'
    this.status = status
  }
}

// The restaurant has no address yet, so the marketplace has no area to show.
export function isAddressMissing(error: unknown): boolean {
  return error instanceof MarketplaceApiError && error.status === 409
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await send(method, path, body, (message) => new MarketplaceApiError(message))
  if (!response.ok) {
    const detail = await readDetail(response)
    throw new MarketplaceApiError(
      response.status >= 500 || !detail ? SERVER_ERROR : detail,
      response.status,
    )
  }
  return (await response.json()) as T
}

export function listMarketplaceVendors(): Promise<MarketplaceVendor[]> {
  return request<MarketplaceVendor[]>('GET', '/api/marketplace/vendors')
}

export function comparePrices(query: string): Promise<PriceComparison[]> {
  return request<PriceComparison[]>(
    'GET',
    `/api/marketplace/products?q=${encodeURIComponent(query)}`,
  )
}

export interface ProductChoice {
  marketplace_product_id: string
  ingredient_id: string // the restaurant's ingredient this product is for
}

export interface AddToMyVendorsResult {
  vendor: ApiVendor
  created_vendor: boolean // false when the products went into the existing copy
  added_items: ApiVendorItem[]
  already_added_product_ids: string[]
}

// Copies the vendor and the chosen products into the restaurant's vendors. Adding a vendor
// that was already added puts the new products into the existing copy.
export function addToMyVendors(
  marketplaceVendorId: string,
  products: ProductChoice[],
): Promise<AddToMyVendorsResult> {
  return request<AddToMyVendorsResult>(
    'POST',
    `/api/marketplace/vendors/${encodeURIComponent(marketplaceVendorId)}/add`,
    { products },
  )
}
