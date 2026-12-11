// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { AnimatePresence, MotionConfig } from 'motion/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApproveOrdersCard } from './ApproveOrdersCard'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const ORDERS = [
  { id: 'costco', vendor: 'Costco', total: 434, delivery: 'Wed, Oct 14' },
  { id: 'iga', vendor: 'IGA', total: 312, delivery: 'Thu, Oct 15' },
]

// prefersReducedMotion() reads this; without it (jsdom) motion counts as reduced.
function motion(reduce: boolean) {
  vi.stubGlobal(
    'matchMedia',
    vi.fn().mockReturnValue({
      matches: reduce,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }),
  )
}

function renderCard(onApproved = vi.fn(), onClose = vi.fn()) {
  render(
    <MotionConfig reducedMotion="always">
      <AnimatePresence>
        <ApproveOrdersCard orders={ORDERS} onApproved={onApproved} onClose={onClose} />
      </AnimatePresence>
    </MotionConfig>,
  )
  return { onApproved, onClose }
}

describe('ApproveOrdersCard', () => {
  it('ticks off each order in turn, shows the total, and closes with Done', async () => {
    motion(false)
    const { onApproved, onClose } = renderCard()

    expect(screen.getByRole('dialog', { name: 'Approving your orders…' })).toBeTruthy()
    await waitFor(() => expect(onApproved).toHaveBeenCalledWith('costco'), { timeout: 2000 })
    expect(onApproved).not.toHaveBeenCalledWith('iga')
    await waitFor(() => expect(onApproved).toHaveBeenCalledWith('iga'), { timeout: 2000 })
    await waitFor(
      () => expect(screen.getByRole('dialog', { name: '2 orders approved' })).toBeTruthy(),
      { timeout: 2000 },
    )
    await waitFor(() => expect(screen.getByText('$746')).toBeTruthy(), { timeout: 2000 })

    fireEvent.click(screen.getByRole('button', { name: 'Done' }))
    expect(onClose).toHaveBeenCalledTimes(1)
  }, 10_000) // real timers: give a busy machine room

  it('never holds the user up: Done and Esc close it before every order is ticked', () => {
    motion(false)
    const { onApproved, onClose } = renderCard()

    expect((screen.getByRole('button', { name: 'Done' }) as HTMLButtonElement).disabled).toBe(false)
    fireEvent.keyDown(window, { key: 'Escape' })
    expect(onClose).toHaveBeenCalledTimes(1)
    expect(onApproved).not.toHaveBeenCalled() // the page approves what is left (RecommendedOrders)
  })

  it('ticks every order at once with reduced motion', async () => {
    motion(true)
    const { onApproved } = renderCard()

    await waitFor(
      () => expect(screen.getByRole('dialog', { name: '2 orders approved' })).toBeTruthy(),
      { timeout: 2000 },
    )
    expect(onApproved).toHaveBeenCalledTimes(2)
    expect(screen.getByText('$746')).toBeTruthy()
  })
})
