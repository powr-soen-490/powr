// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { PowrLoader } from './PowrLoader'
import { LoadingRegion, Skeleton, SkeletonCard, SkeletonRows, SkeletonText } from './Skeleton'
import { Segmented } from './Segmented'

afterEach(cleanup)

describe('PowrLoader', () => {
  it('shows the logo and says what is loading', () => {
    render(<PowrLoader message="Getting your dashboard ready…" />)
    const status = screen.getByRole('status')
    expect(status.textContent).toContain('Getting your dashboard ready…')
    expect(screen.getByRole('img', { name: 'POWR' })).toBeTruthy()
  })

  it('has a default message', () => {
    render(<PowrLoader />)
    expect(screen.getByText('Loading your kitchen…')).toBeTruthy()
  })
})

describe('Skeletons', () => {
  it('tell screen readers what is loading and hide the shapes', () => {
    const { container } = render(
      <LoadingRegion label="Loading the menu…">
        <SkeletonCard lines={2} media />
        <SkeletonRows rows={3} />
        <SkeletonText lines={2} />
        <Skeleton width={40} height={40} radius={8} />
      </LoadingRegion>,
    )
    const region = screen.getByRole('status')
    expect(region.getAttribute('aria-busy')).toBe('true')
    expect(region.textContent).toBe('Loading the menu…')
    expect(container.querySelectorAll('.skeleton-row')).toHaveLength(3)
    expect(container.querySelector('.skeleton-text')?.children).toHaveLength(2)
  })
})

describe('Segmented', () => {
  it('draws the sliding highlight only behind the chosen option', () => {
    const onChange = vi.fn()
    const { container } = render(<Segmented label="View" options={['By supplier', 'By ingredient']} value="By supplier" onChange={onChange} />)
    expect(container.querySelectorAll('.segmented-pill')).toHaveLength(1)
    expect(screen.getByRole('button', { name: 'By supplier' }).getAttribute('aria-pressed')).toBe('true')
    fireEvent.click(screen.getByRole('button', { name: 'By ingredient' }))
    expect(onChange).toHaveBeenCalledWith('By ingredient')
  })
})
