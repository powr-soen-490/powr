// Source-File AI Declaration
// AI contribution: 50% or more AI-generated
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { AnimatePresence, MotionConfig } from 'motion/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { PlugInScreen } from './PlugInScreen'

afterEach(cleanup)

describe('PlugInScreen', () => {
  it('covers the page, plugs the two cables together, then finishes', async () => {
    const onCovered = vi.fn()
    const onDone = vi.fn()
    render(
      <MotionConfig reducedMotion="always">
        <AnimatePresence>
          <PlugInScreen onCovered={onCovered} onDone={onDone} />
        </AnimatePresence>
      </MotionConfig>,
    )

    expect(screen.getByRole('heading', { name: 'Plugging in to Toast…' })).toBeTruthy()
    await waitFor(() => expect(onCovered).toHaveBeenCalledTimes(1))
    await waitFor(() => expect(screen.getByRole('heading', { name: 'Toast connection' })).toBeTruthy())
    expect(document.querySelector('.plugin-plug.linked')).toBeTruthy()
    await waitFor(() => expect(onDone).toHaveBeenCalledTimes(1), { timeout: 3000 })
    expect(onCovered).toHaveBeenCalledTimes(1)
  })
})
