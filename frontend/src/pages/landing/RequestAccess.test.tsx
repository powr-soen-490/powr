// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { act } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import i18n from '../../lib/i18n'
import fr from '../../locales/fr/landing.json'
import { submitAccessRequest } from '../../api/accessRequests'
import { trackEvent } from '../../lib/usage'
import { RequestAccess } from './RequestAccess'

vi.mock('../../api/accessRequests', () => ({ submitAccessRequest: vi.fn(() => Promise.resolve()) }))
vi.mock('../../lib/usage', () => ({ trackEvent: vi.fn() }))

const THANKS = 'Thanks, we’ll be in touch.'

function form() {
  return within(screen.getByRole('form', { name: 'Request access' }))
}

function fillRequired() {
  fireEvent.change(form().getByLabelText('Your name'), { target: { value: 'John Smith' } })
  fireEvent.change(form().getByLabelText('Email'), { target: { value: 'john@example.com' } })
  fireEvent.change(form().getByLabelText('Restaurant name'), {
    target: { value: 'Olive Street Kitchen' },
  })
  fireEvent.change(form().getByLabelText('City'), { target: { value: 'Tampa' } })
}

function submit() {
  fireEvent.click(form().getByRole('button', { name: 'Request access' }))
}

afterEach(async () => {
  cleanup()
  vi.clearAllMocks()
  await i18n.changeLanguage('en')
  localStorage.clear()
})

describe('Request access form', () => {
  it('limits each field to the length the server accepts', () => {
    render(<RequestAccess />)
    const limits: Array<[string | RegExp, number]> = [
      ['Your name', 200],
      ['Email', 254],
      ['Restaurant name', 200],
      ['City', 100],
      [/Restaurant website/, 500],
      [/^Note/, 2000],
    ]

    for (const [label, limit] of limits) {
      const field = form().getByLabelText(label) as HTMLInputElement | HTMLTextAreaElement
      expect(field.maxLength).toBe(limit)
    }
  })

  it('counts each submission as a usage event, even when sending fails', async () => {
    vi.mocked(submitAccessRequest).mockRejectedValueOnce(new Error('offline'))
    render(<RequestAccess />)
    fillRequired()

    submit()

    expect(await screen.findByText(THANKS)).toBeTruthy()
    expect(trackEvent).toHaveBeenCalledExactlyOnceWith('access_request_submitted')
  })

  it('sends the request and thanks the visitor', async () => {
    render(<RequestAccess />)
    fillRequired()

    submit()

    expect(await screen.findByText(THANKS)).toBeTruthy()
    expect(submitAccessRequest).toHaveBeenCalledExactlyOnceWith({
      name: 'John Smith',
      email: 'john@example.com',
      restaurant_name: 'Olive Street Kitchen',
      city: 'Tampa',
      pos: 'toast',
      website: null,
      note: null,
      company_fax: '',
    })
    expect(screen.queryByRole('form', { name: 'Request access' })).toBeNull()
  })

  it('marks another POS and trims optional fields', async () => {
    render(<RequestAccess />)
    fillRequired()
    fireEvent.click(form().getByLabelText('Other POS'))
    fireEvent.change(form().getByLabelText(/Restaurant website/), {
      target: { value: '  https://olive.example  ' },
    })
    fireEvent.change(form().getByLabelText(/Note/), { target: { value: '   ' } })

    submit()

    await screen.findByText(THANKS)
    expect(submitAccessRequest).toHaveBeenCalledWith(
      expect.objectContaining({ pos: 'other', website: 'https://olive.example', note: null }),
    )
  })

  it('does not send an incomplete form', () => {
    render(<RequestAccess />)
    fillRequired()
    fireEvent.change(form().getByLabelText('City'), { target: { value: '' } })

    submit()

    expect(submitAccessRequest).not.toHaveBeenCalled()
    expect(trackEvent).not.toHaveBeenCalled()
    expect((form().getByLabelText('City') as HTMLInputElement).validity.valueMissing).toBe(true)
    expect(screen.queryByText(THANKS)).toBeNull()
  })

  it('still thanks the visitor when sending fails', async () => {
    vi.mocked(submitAccessRequest).mockRejectedValueOnce(new Error('offline'))
    render(<RequestAccess />)
    fillRequired()

    submit()

    expect(await screen.findByText(THANKS)).toBeTruthy()
  })

  it('thanks the visitor in French', async () => {
    render(<RequestAccess />)
    await act(() => i18n.changeLanguage('fr'))
    const french = within(screen.getByRole('form', { name: fr.request.form.label }))
    fireEvent.change(french.getByLabelText(fr.request.form.name), {
      target: { value: 'Jean Tremblay' },
    })
    fireEvent.change(french.getByLabelText(fr.request.form.email), {
      target: { value: 'jean@example.com' },
    })
    fireEvent.change(french.getByLabelText(fr.request.form.restaurant), {
      target: { value: 'Chez Jean' },
    })
    fireEvent.change(french.getByLabelText(fr.request.form.city), { target: { value: 'Montréal' } })

    fireEvent.click(french.getByRole('button', { name: fr.request.form.submit }))

    expect(await screen.findByText(fr.request.thanks)).toBeTruthy()
  })

  it('keeps focus where it is when the language changes after sending', async () => {
    render(
      <>
        <button type="button">Elsewhere</button>
        <RequestAccess />
      </>,
    )
    fillRequired()
    submit()
    await screen.findByText(THANKS)
    const elsewhere = screen.getByRole('button', { name: 'Elsewhere' })
    elsewhere.focus()

    await act(() => i18n.changeLanguage('fr'))

    expect(document.activeElement).toBe(elsewhere)
  })

  it('accepts a website typed without https://', async () => {
    render(<RequestAccess />)
    fillRequired()
    fireEvent.change(form().getByLabelText(/Restaurant website/), {
      target: { value: 'www.olive.example' },
    })

    submit()

    await screen.findByText(THANKS)
    expect(submitAccessRequest).toHaveBeenCalledWith(
      expect.objectContaining({ website: 'www.olive.example' }),
    )
  })
})
