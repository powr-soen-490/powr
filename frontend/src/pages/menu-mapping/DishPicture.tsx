// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import { PictureDropZone } from '../../components/PictureDropZone'
import { FoodIcon } from '../../components/FoodIcon'
import { dishPlaceholder } from '../../lib/dishPicture'
import {
  menuItemPictureKey,
  PictureError,
  savePicture,
  squarePicture,
  usePicture,
} from '../../lib/pictures'

// A dish's tile: its uploaded photo, or a placeholder until there is one.
export function DishPicture({
  itemId,
  name,
  size,
}: {
  itemId: string
  name: string
  size: 'small' | 'large'
}) {
  const picture = usePicture(menuItemPictureKey(itemId))
  return (
    <span className={`mm-dish-picture ${size}${picture ? ' food-photo' : ''}`} aria-hidden="true">
      {picture ? <img src={picture} alt="" /> : <FoodIcon {...dishPlaceholder(name)} />}
    </span>
  )
}

// Add, replace or remove a dish's photo. Kept in this browser until the API stores pictures
// (#192), and saved straight away: a photo is not part of the recipe, so it needs no Save.
export function DishPictureEditor({
  itemId,
  name,
  disabled,
}: {
  itemId: string
  name: string
  disabled: boolean
}) {
  const key = menuItemPictureKey(itemId)
  const picture = usePicture(key)
  const [error, setError] = useState<string | null>(null)

  async function pick(file: File) {
    setError(null)
    try {
      if (!savePicture(key, await squarePicture(file, 256))) {
        setError('This browser has no room left to keep the photo.')
      }
    } catch (problem) {
      setError(
        problem instanceof PictureError
          ? problem.message
          : 'That picture could not be opened. Try a JPG or PNG.',
      )
    }
  }

  return (
    <div className="mm-dish-photo">
      {disabled ? null : (
        <PictureDropZone
          subject="dish photo"
          hasPicture={picture !== null}
          removeLabel={`Remove the photo of ${name}`}
          onPick={(file) => void pick(file)}
          onRemove={() => {
            setError(null)
            savePicture(key, null)
          }}
        />
      )}
      {error && (
        <p className="field-error" role="alert">
          {error}
        </p>
      )}
    </div>
  )
}
