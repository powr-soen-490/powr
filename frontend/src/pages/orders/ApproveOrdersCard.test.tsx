// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { AnimatePresence, MotionConfig } from 'motion/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApproveOrdersCard } from './ApproveOrdersCard'

afterEach(cleanup)

const ORDERS = [
  { id: 'costco', vendor: 'Costco', total: 434, delivery: 'Wed, Oct 14' },
  { id: 'iga', vendor: 'IGA', total: 312, delivery: 'Thu, Oct 15' },
]

describe('ApproveOrdersCard', () => {
  it('ticks off each order in turn, shows the total, and closes with Done', async () => {
    const onApproved = vi.fn()
    const onClose = vi.fn()
    render(
      <MotionConfig reducedMotion="always">
        <AnimatePresence>
          <ApproveOrdersCard orders={ORDERS} onApproved={onApproved} onClose={onClose} />
        </AnimatePresence>
      </MotionConfig>,
    )

    expect(screen.getByRole('dialog', { name: 'Approving your orders…' })).toBeTruthy()
    expect((screen.getByRole('button', { name: 'Done' }) as HTMLButtonElement).disabled).toBe(true)
    await waitFor(() => expect(onApproved).toHaveBeenCalledWith('costco'), { timeout: 2000 })
    expect(onApproved).not.toHaveBeenCalledWith('iga')
    await waitFor(() => expect(onApproved).toHaveBeenCalledWith('iga'), { timeout: 2000 })
    await waitFor(() => expect(screen.getByRole('dialog', { name: '2 orders approved' })).toBeTruthy(), { timeout: 2000 })
    expect(screen.getByText('$746')).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'Done' }))
    expect(onClose).toHaveBeenCalledTimes(1)
  })
})
