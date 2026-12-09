// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { DishPicture, DishPictureEditor } from './DishPicture'

// jsdom can't decode or resize images, so the resize step returns a fixed picture.
vi.mock('../../lib/pictures', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../lib/pictures')>()
  return { ...actual, squarePicture: vi.fn(async () => 'data:image/jpeg;base64,PHOTO') }
})

afterEach(() => {
  cleanup()
  localStorage.clear()
})

function renderBoth() {
  return render(
    <>
      <DishPicture itemId="item-1" name="BEEF AND LAMB GYRO PITA" size="large" />
      <DishPictureEditor itemId="item-1" name="Beef and lamb gyro pita" disabled={false} />
    </>,
  )
}

const tile = (container: HTMLElement) => container.querySelector('.mm-dish-picture') as HTMLElement
const shownIcon = (container: HTMLElement) =>
  tile(container).querySelector('svg')?.getAttribute('data-icon')
const fileInput = (container: HTMLElement) =>
  container.querySelector('input[type="file"]') as HTMLInputElement

describe('dish pictures', () => {
  it('shows a placeholder until a photo is added', () => {
    const { container } = renderBoth()

    expect(shownIcon(container)).toBe('Hamburger')
    expect(tile(container).querySelector('img')).toBeNull()
  })

  it('shows the uploaded photo and keeps it in the browser', async () => {
    const { container } = renderBoth()

    await act(async () => {
      fireEvent.change(fileInput(container), {
        target: { files: [new File(['x'], 'gyro.jpg', { type: 'image/jpeg' })] },
      })
    })

    expect(tile(container).querySelector('img')?.getAttribute('src')).toBe(
      'data:image/jpeg;base64,PHOTO',
    )
    expect(localStorage.getItem('powr.picture.menu-item.item-1')).toBe(
      'data:image/jpeg;base64,PHOTO',
    )
  })

  it('removes the photo and goes back to the placeholder', () => {
    localStorage.setItem('powr.picture.menu-item.item-1', 'data:image/jpeg;base64,OLD')
    const { container } = renderBoth()
    expect(tile(container).querySelector('img')).not.toBeNull()

    fireEvent.click(
      screen.getByRole('button', { name: 'Remove the photo of Beef and lamb gyro pita' }),
    )

    expect(shownIcon(container)).toBe('Hamburger')
    expect(localStorage.getItem('powr.picture.menu-item.item-1')).toBeNull()
  })

  it("keeps each dish's photo separate", () => {
    localStorage.setItem('powr.picture.menu-item.item-1', 'data:image/jpeg;base64,GYRO')
    const { container } = render(
      <DishPicture itemId="item-2" name="GREEK VILLAGE SALAD" size="small" />,
    )

    expect(shownIcon(container)).toBe('Leaf')
  })
})
