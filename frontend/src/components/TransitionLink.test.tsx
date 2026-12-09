// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MemoryRouter, Route, Routes } from 'react-router'
import { TransitionLink } from './TransitionLink'

function renderAt(onClick?: () => void) {
  return render(
    <MemoryRouter initialEntries={['/login']}>
      <Routes>
        <Route
          path="/login"
          element={
            <TransitionLink to="/signup" onClick={onClick}>
              Create an account
            </TransitionLink>
          }
        />
        <Route path="/signup" element={<p>Sign-up page</p>} />
      </Routes>
    </MemoryRouter>,
  )
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  delete (document as { startViewTransition?: unknown }).startViewTransition
})

describe('TransitionLink', () => {
  it('navigates inside a view transition when the browser supports it', async () => {
    vi.stubGlobal('matchMedia', vi.fn().mockReturnValue({ matches: false }))
    const start = vi.fn((update: () => Promise<void>) => {
      void update()
    })
    Object.assign(document, { startViewTransition: start })
    const onClick = vi.fn()
    renderAt(onClick)

    fireEvent.click(screen.getByRole('link', { name: 'Create an account' }))

    expect(onClick).toHaveBeenCalledOnce()
    expect(start).toHaveBeenCalledOnce()
    expect(await screen.findByText('Sign-up page')).toBeTruthy()
  })

  it('navigates straight away without the View Transitions API', async () => {
    renderAt()
    fireEvent.click(screen.getByRole('link', { name: 'Create an account' }))
    expect(await screen.findByText('Sign-up page')).toBeTruthy()
  })

  it('leaves ctrl-click to the browser', () => {
    renderAt()
    const link = screen.getByRole('link', { name: 'Create an account' })
    expect(link.getAttribute('href')).toBe('/signup')
    fireEvent.click(link, { ctrlKey: true })
    expect(screen.queryByText('Sign-up page')).toBeNull()
  })
})
