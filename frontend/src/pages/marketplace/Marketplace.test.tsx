// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { MarketplaceVendor, PriceComparison } from '../../api/marketplace'
import { ToastProvider } from '../../components/Toast'
import { MockDataProvider } from '../../mocks/MockDataProvider'
import { Inventory } from '../Inventory'
import { Marketplace } from './Marketplace'

const VENDORS = 'GET /api/marketplace/vendors'
const fetchMock = vi.fn<typeof fetch>()

const aegean: MarketplaceVendor = {
  id: 'm-aegean',
  name: 'Aegean Imports Wholesale',
  description: 'Greek and Mediterranean specialties.',
  contact_email: 'orders@aegeanimports.example',
  contact_phone: '(954) 555-0163',
  city: 'Fort Lauderdale',
  region: 'FL',
  delivery_weekdays: [0, 2, 4],
  order_minimum_amount: '250.00',
  my_vendor_id: 'v-1',
  products: [
    {
      id: 'p-feta',
      ingredient_name: 'Feta',
      product_name: 'Greek PDO feta',
      kind: 'mass',
      unit: 'kg',
      pack_description: '2 kg tub',
      pack_size_base_unit: '2000',
      price_per_pack: '27.80',
      price_per_unit: '13.90',
      price_source: 'Sample data',
      price_updated_at: '2026-11-28T12:00:00Z',
      is_stale: false,
    },
    {
      id: 'p-oil',
      ingredient_name: 'Olive oil',
      product_name: 'Greek EVOO',
      kind: 'volume',
      unit: 'L',
      pack_description: '3 L tin',
      pack_size_base_unit: '3000',
      price_per_pack: '36.00',
      price_per_unit: '12.00',
      price_source: 'Sample data',
      price_updated_at: '2026-11-28T12:00:00Z',
      is_stale: false,
    },
  ],
}
const biscayne: MarketplaceVendor = {
  ...aegean,
  id: 'm-biscayne',
  name: 'Biscayne Kitchen Supply',
  city: 'Miami',
  my_vendor_id: null,
  products: [],
}

function quote(
  id: string,
  vendor: MarketplaceVendor,
  perUnit: string,
  changes: Partial<PriceComparison> = {},
): PriceComparison {
  return {
    type: 'quote',
    id,
    ingredient_name: 'Feta',
    product_name: `${vendor.name} feta`,
    kind: 'mass',
    unit: 'kg',
    pack_description: '2 kg tub',
    pack_size_base_unit: '2000',
    price_per_pack: '27.80',
    price_per_pack_high: null,
    price_per_unit: perUnit,
    price_per_unit_high: null,
    source: 'Sample data',
    price_updated_at: '2026-11-28T12:00:00Z',
    is_stale: false,
    vendor: {
      id: vendor.id,
      name: vendor.name,
      city: vendor.city,
      delivery_weekdays: vendor.delivery_weekdays,
      order_minimum_amount: vendor.order_minimum_amount,
      my_vendor_id: vendor.my_vendor_id,
    },
    market_name: null,
    ...changes,
  }
}

const fetaRows: PriceComparison[] = [
  quote('q-biscayne', biscayne, '11.50', {
    is_stale: true,
    price_updated_at: '2026-10-17T12:00:00Z',
  }),
  quote('q-aegean', aegean, '13.90'),
  {
    ...quote('r-usda', aegean, '10.00'),
    type: 'reference',
    product_name: 'Domestic, from Florida',
    price_per_unit_high: '12.00',
    vendor: null,
    market_name: 'Miami Terminal Market',
    source: 'USDA AMS Market News, report MH_FV020',
  },
]

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function serve(routes: Record<string, Response>) {
  fetchMock.mockImplementation(async (input, init) => {
    const key = `${init?.method ?? 'GET'} ${String(input)}`
    const reply = routes[key]
    if (!reply) throw new Error(`Unexpected request: ${key}`)
    return reply.clone()
  })
}

function searchFor(text: string) {
  fireEvent.change(screen.getByLabelText('Search an ingredient'), { target: { value: text } })
}

// The vendor (or market) name of each row, top to bottom
function vendorColumn(): string[] {
  const rows = within(screen.getByRole('table')).getAllByRole('row').slice(1)
  return rows.map((row) => row.querySelector('td .strong')?.textContent ?? '')
}

describe('Marketplace', () => {
  beforeEach(() => {
    fetchMock.mockReset()
    vi.stubGlobal('fetch', fetchMock)
  })

  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  it('lists the vendors that deliver to the restaurant', async () => {
    serve({ [VENDORS]: json([aegean, biscayne]) })
    render(
      <ToastProvider>
        <Marketplace />
      </ToastProvider>,
    )

    const card = await screen.findByRole('article', { name: 'Aegean Imports Wholesale' })
    expect(within(card).getByText('In my vendors')).not.toBeNull()
    expect(within(card).getByText('Sells Feta, Olive oil')).not.toBeNull()
    expect(within(card).getByText('Mon, Wed, Fri')).not.toBeNull()
    expect(within(card).getByText('$250.00 minimum')).not.toBeNull()
    const other = screen.getByRole('article', { name: 'Biscayne Kitchen Supply' })
    expect(within(other).queryByText('In my vendors')).toBeNull()
  })

  it('asks for the address when the restaurant has none', async () => {
    serve({
      [VENDORS]: json(
        { detail: "Add your restaurant's address in Settings to see vendors near you." },
        409,
      ),
    })
    const open = vi.fn()
    render(
      <ToastProvider>
        <Marketplace onOpenRestaurantDetails={open} />
      </ToastProvider>,
    )

    fireEvent.click(await screen.findByRole('button', { name: 'Open Restaurant details' }))
    expect(open).toHaveBeenCalledOnce()
    expect(screen.queryByLabelText('Search an ingredient')).toBeNull()
  })

  it('compares prices per unit, cheapest first, with sources and labels', async () => {
    serve({
      [VENDORS]: json([aegean, biscayne]),
      'GET /api/marketplace/products?q=feta': json(fetaRows),
    })
    render(
      <ToastProvider>
        <Marketplace />
      </ToastProvider>,
    )
    await screen.findByRole('article', { name: 'Aegean Imports Wholesale' })

    searchFor(' feta ')
    await screen.findByRole('table')
    expect(vendorColumn()).toEqual([
      'Miami Terminal Market',
      'Biscayne Kitchen Supply',
      'Aegean Imports Wholesale',
    ])
    const [usda, cheapest, mine] = within(screen.getByRole('table')).getAllByRole('row').slice(1)
    expect(within(usda).getByText('Reference price')).not.toBeNull()
    expect(within(usda).getByText('$10.00–$12.00 / kg')).not.toBeNull()
    expect(within(usda).queryByText('Cheapest')).toBeNull() // a benchmark, not a quote
    expect(within(cheapest).getByText('Cheapest')).not.toBeNull()
    expect(within(cheapest).getByText('Stale')).not.toBeNull()
    expect(within(mine).getByText('In my vendors')).not.toBeNull()
    expect(within(usda).getByText('USDA AMS Market News, report MH_FV020')).not.toBeNull()
  })

  it('lets Marco change the sort order', async () => {
    serve({ [VENDORS]: json([aegean]), 'GET /api/marketplace/products?q=feta': json(fetaRows) })
    render(
      <ToastProvider>
        <Marketplace />
      </ToastProvider>,
    )
    searchFor('feta')
    await screen.findByRole('table')

    fireEvent.change(screen.getByLabelText('Sort by'), { target: { value: 'price-desc' } })
    expect(vendorColumn()).toEqual([
      'Aegean Imports Wholesale',
      'Biscayne Kitchen Supply',
      'Miami Terminal Market',
    ])
    fireEvent.change(screen.getByLabelText('Sort by'), { target: { value: 'updated' } })
    // Biscayne's stale price is the oldest
    expect(vendorColumn()).toEqual([
      'Aegean Imports Wholesale',
      'Miami Terminal Market',
      'Biscayne Kitchen Supply',
    ])
    fireEvent.change(screen.getByLabelText('Sort by'), { target: { value: 'vendor' } })
    expect(vendorColumn()).toEqual([
      'Aegean Imports Wholesale',
      'Biscayne Kitchen Supply',
      'Miami Terminal Market',
    ])
  })

  it('says when no vendor sells the ingredient', async () => {
    serve({ [VENDORS]: json([aegean]), 'GET /api/marketplace/products?q=saffron': json([]) })
    render(
      <ToastProvider>
        <Marketplace />
      </ToastProvider>,
    )
    searchFor('saffron')
    expect(
      await screen.findByText('No vendor near you sells “saffron”. Try another ingredient.'),
    ).not.toBeNull()
  })

  it('shows a failed search in place of the table, not as a page error', async () => {
    serve({
      [VENDORS]: json([aegean]),
      'GET /api/marketplace/products?q=feta': json(
        { detail: 'Could not load the marketplace. Try again.' },
        500,
      ),
    })
    render(
      <ToastProvider>
        <Marketplace />
      </ToastProvider>,
    )
    searchFor('feta')
    expect(await screen.findByText(/Couldn't compare prices for “feta”/)).not.toBeNull()
    expect(screen.queryByText('Comparing prices…')).toBeNull()
    expect(screen.queryByText('Something went wrong.')).toBeNull()
  })

  it('opens from the Marketplace tab of the Vendors page', async () => {
    serve({ 'GET /api/vendors': json([]), [VENDORS]: json([aegean]) })
    render(
      <MockDataProvider>
        <ToastProvider>
          <Inventory />
        </ToastProvider>
      </MockDataProvider>,
    )
    expect(screen.getByRole('region', { name: 'Vendor items' })).not.toBeNull()

    fireEvent.click(screen.getByRole('button', { name: 'Marketplace' }))
    expect(await screen.findByRole('article', { name: 'Aegean Imports Wholesale' })).not.toBeNull()
    expect(screen.queryByRole('region', { name: 'Vendor items' })).toBeNull()
  })
})
