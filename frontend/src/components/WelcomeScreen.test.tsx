// Source-File AI Declaration
// AI contribution: 50% or more AI-generated
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { AnimatePresence, MotionConfig } from 'motion/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { WelcomeScreen } from './WelcomeScreen'

afterEach(cleanup)

describe('WelcomeScreen', () => {
  it('greets the restaurant, covers the page, ticks every step, then finishes', async () => {
    const onCovered = vi.fn()
    const onDone = vi.fn()
    render(
      <MotionConfig reducedMotion="always">
        <AnimatePresence>
          <WelcomeScreen
            title="Welcome back"
            name="Mykonos Grill"
            onCovered={onCovered}
            onDone={onDone}
          />
        </AnimatePresence>
      </MotionConfig>,
    )

    expect(screen.getByRole('heading', { name: 'Welcome back, Mykonos Grill' })).toBeTruthy()
    expect(screen.getByText('Getting your dashboard ready')).toBeTruthy()
    await waitFor(() => expect(onCovered).toHaveBeenCalledTimes(1))
    await waitFor(() => expect(onDone).toHaveBeenCalledTimes(1), { timeout: 3000 })
    expect(document.querySelectorAll('.welcome-steps li.done')).toHaveLength(3)
    expect(screen.getByRole('img', { name: 'powr' })).toBeTruthy()
    expect(onCovered).toHaveBeenCalledTimes(1)
  })

  it('leaves out the name when the restaurant has none', () => {
    render(<WelcomeScreen title="Welcome to POWR" onCovered={() => {}} onDone={() => {}} />)

    expect(screen.getByRole('heading', { name: 'Welcome to POWR' })).toBeTruthy()
  })

  it('ends at once on Esc or a click, covering the page first, and only once', () => {
    const onCovered = vi.fn()
    const onDone = vi.fn()
    render(<WelcomeScreen title="Welcome back" onCovered={onCovered} onDone={onDone} />)

    fireEvent.keyDown(window, { key: 'Escape' })
    expect(onCovered).toHaveBeenCalledTimes(1)
    expect(onDone).toHaveBeenCalledTimes(1)

    fireEvent.click(screen.getByRole('status'))
    expect(onCovered).toHaveBeenCalledTimes(1)
    expect(onDone).toHaveBeenCalledTimes(1)
  })
})
