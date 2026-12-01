// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { ingredientPictureKey, usePicture } from '../lib/pictures'

// An ingredient's tile: the picture uploaded on the Vendors page, or the emoji placeholder from
// lib/food.ts (or the page's mock data) until there is one. Each page keeps its own tile class.
export function FoodPicture({ name, placeholder, className, picture }: {
  name: string
  placeholder: string
  className: string
  // Shows this picture instead of the saved one, e.g. an unsaved choice in the item dialog.
  picture?: string | null
}) {
  const saved = usePicture(ingredientPictureKey(name))
  const shown = picture === undefined ? saved : picture
  return (
    <span className={`${className}${shown ? ' food-photo' : ''}`} aria-hidden="true">
      {shown ? <img src={shown} alt="" /> : placeholder}
    </span>
  )
}
