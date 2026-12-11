// Source-File AI Declaration
// AI contribution: 50% or more AI-generated
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { EULA_SECTIONS, EULA_VERSION } from '../../lib/eula'
import EulaDialog from './EulaDialog'

beforeAll(() => {
  // jsdom has no modal dialogs.
  HTMLDialogElement.prototype.showModal = function showModal(this: HTMLDialogElement) {
    this.open = true
  }
  HTMLDialogElement.prototype.close = function close(this: HTMLDialogElement) {
    this.open = false
  }
})

afterEach(cleanup)

describe('EulaDialog', () => {
  it('shows the real agreement, with its version and every section', () => {
    render(<EulaDialog onAccept={() => {}} onDecline={() => {}} onDismiss={() => {}} />)
    const agreement = screen.getByRole('region', { name: 'Agreement text' })

    expect(agreement.textContent).toContain(`Version ${EULA_VERSION}`)
    for (const section of EULA_SECTIONS) {
      expect(screen.getByRole('heading', { name: section.title })).toBeTruthy()
    }
    expect(agreement.textContent).toContain('Forecasts can be wrong')
    expect(agreement.textContent).toContain('powrcapstone@gmail.com')
  })

  it('reports accept and decline', () => {
    const onAccept = vi.fn()
    const onDecline = vi.fn()
    render(<EulaDialog onAccept={onAccept} onDecline={onDecline} onDismiss={() => {}} />)

    fireEvent.click(screen.getByRole('button', { name: 'Decline' }))
    fireEvent.click(screen.getByRole('button', { name: 'Accept' }))

    expect(onDecline).toHaveBeenCalledTimes(1)
    expect(onAccept).toHaveBeenCalledTimes(1)
  })
})
