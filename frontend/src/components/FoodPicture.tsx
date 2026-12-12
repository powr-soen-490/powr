// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { foodFor } from '../lib/food'
import { ingredientPictureKey, usePicture } from '../lib/pictures'
import { FoodIcon } from './FoodIcon'

// An ingredient's tile: the picture uploaded on the Vendors page, or its icon from lib/food.ts
// (the first letter when the catalog has none) until there is one. Each page keeps its own
// tile class.
export function FoodPicture({
  name,
  className,
  picture,
}: {
  name: string
  className: string
  // Shows this picture instead of the saved one, e.g. an unsaved choice in the item dialog.
  picture?: string | null
}) {
  const saved = usePicture(ingredientPictureKey(name))
  const shown = picture === undefined ? saved : picture
  const food = foodFor(name)
  return (
    <span className={`${className}${shown ? ' food-photo' : ''}`} aria-hidden="true">
      {shown ? <img src={shown} alt="" /> : <FoodIcon icon={food.icon} letter={food.letter} />}
    </span>
  )
}
