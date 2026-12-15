// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useState } from 'react'

// Uploaded pictures (the restaurant photo, ingredient and menu item pictures), kept in this browser as small
// JPEG data URLs until the API stores them (#192). Shrunk first so a few dozen fit in storage.

const CHANGED = 'powr:pictures-changed'
const PREFIX = 'powr.picture.'

export const restaurantPictureKey = (restaurantId: string) => `restaurant.${restaurantId}`
// By name, because the mock pages share ingredients by name, not by id.
export const ingredientPictureKey = (name: string) => `ingredient.${name.trim().toLowerCase()}`
// By id: menu items come from the real API (Menu Mapping), so each dish keeps its own picture.
export const menuItemPictureKey = (menuItemId: string) => `menu-item.${menuItemId}`

export function readPicture(key: string): string | null {
  try {
    return localStorage.getItem(PREFIX + key)
  } catch {
    return null // Storage blocked: no picture, not an error.
  }
}

// Saves a picture, or removes it with null. False when the browser refused (storage full).
export function savePicture(key: string, picture: string | null): boolean {
  let saved = true
  try {
    if (picture) localStorage.setItem(PREFIX + key, picture)
    else localStorage.removeItem(PREFIX + key)
  } catch {
    saved = false
  }
  window.dispatchEvent(new Event(CHANGED))
  return saved
}

// The saved picture, updated when it changes on this page or in another tab.
export function usePicture(key: string | undefined): string | null {
  const [picture, setPicture] = useState(() => (key ? readPicture(key) : null))

  useEffect(() => {
    if (!key) return
    const refresh = () => setPicture(readPicture(key))
    refresh()
    window.addEventListener(CHANGED, refresh)
    window.addEventListener('storage', refresh)
    return () => {
      window.removeEventListener(CHANGED, refresh)
      window.removeEventListener('storage', refresh)
    }
  }, [key])

  return picture
}

export class PictureError extends Error {}

// Crops the middle square of an image file and shrinks it to size x size pixels.
export async function squarePicture(file: File, size: number): Promise<string> {
  if (!file.type.startsWith('image/'))
    throw new PictureError('Choose a picture file, such as a JPG or PNG.')
  let image: ImageBitmap
  try {
    image = await createImageBitmap(file)
  } catch {
    throw new PictureError('That picture could not be opened. Try a JPG or PNG.')
  }
  const side = Math.min(image.width, image.height)
  const canvas = document.createElement('canvas')
  canvas.width = size
  canvas.height = size
  const context = canvas.getContext('2d')
  if (!context) throw new PictureError('This browser cannot resize pictures.')
  context.fillStyle = '#FFFFFF' // JPEG has no transparency: see-through parts turn white, not black.
  context.fillRect(0, 0, size, size)
  context.drawImage(
    image,
    (image.width - side) / 2,
    (image.height - side) / 2,
    side,
    side,
    0,
    0,
    size,
    size,
  )
  image.close()
  return canvas.toDataURL('image/jpeg', 0.85)
}
