// Source-File AI Declaration
// AI contribution: 50% or more AI-generated
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { OpenToastConnection } from '../lib/toastConnect'
import { ToastConnectLink } from './ToastConnectLink'

afterEach(cleanup)

describe('ToastConnectLink', () => {
  it('opens the Toast connection through the app on a plain click', () => {
    const open = vi.fn()
    render(
      <OpenToastConnection value={open}>
        <ToastConnectLink className="btn">Connect Toast</ToastConnectLink>
      </OpenToastConnection>,
    )
    const link = screen.getByRole('link', { name: 'Connect Toast' })

    expect(link.getAttribute('href')).toBe('/app/settings/pos')
    expect(fireEvent.click(link)).toBe(false)
    expect(open).toHaveBeenCalledTimes(1)
  })

  it('leaves Ctrl-click to the browser, for a new tab', () => {
    const open = vi.fn()
    render(
      <OpenToastConnection value={open}>
        <ToastConnectLink>Connect Toast</ToastConnectLink>
      </OpenToastConnection>,
    )

    expect(fireEvent.click(screen.getByRole('link'), { ctrlKey: true })).toBe(true)
    expect(open).not.toHaveBeenCalled()
  })

  it('is a plain link outside the app', () => {
    render(<ToastConnectLink>Connect Toast</ToastConnectLink>)

    expect(fireEvent.click(screen.getByRole('link'))).toBe(true)
  })
})
