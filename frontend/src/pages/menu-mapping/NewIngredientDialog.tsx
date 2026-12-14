// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useState } from 'react'
import { createIngredient, type UnitGroup } from '../../api/recipes'
import { createVendor, listVendors, type ApiVendor } from '../../api/vendors'
import { Button } from '../../components/Button'
import { Dialog } from '../../components/Dialog'
import { FoodPicture } from '../../components/FoodPicture'
import { PictureDropZone } from '../../components/PictureDropZone'
import { NumberField, Select, TextField } from '../../components/fields'
import { foodFor, inCatalog } from '../../lib/food'
import { ingredientPictureKey, PictureError, savePicture, squarePicture } from '../../lib/pictures'
import { refFromIngredient, type IngredientRef } from './recipeDraft'

const NEW_VENDOR = '__new__'

function bannerTitle(name: string, photo: string | null): string {
  if (photo) return 'Your photo'
  return inCatalog(name) ? 'Matched from the picture catalog' : 'No match in the catalog'
}
// Index is the weekday number the vendors API expects (0 = Monday).
const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

// The catalog picture for the typed name, or the photo the user dropped in its place.
function IngredientPhoto({
  name,
  photo,
  onPhoto,
}: {
  name: string
  photo: string | null
  onPhoto: (photo: string | null) => void
}) {
  const [photoError, setPhotoError] = useState<string | null>(null)

  async function pickPhoto(file: File) {
    setPhotoError(null)
    try {
      onPhoto(await squarePicture(file, 128))
    } catch (problem) {
      setPhotoError(
        problem instanceof PictureError
          ? problem.message
          : 'That picture could not be opened. Try a JPG or PNG.',
      )
    }
  }

  return (
    <>
      <div className="new-ingredient-banner">
        <FoodPicture
          name={name}
          className={`new-ingredient-picture ${foodFor(name).kind}`}
          picture={photo ?? undefined}
        />
        <div>
          <strong>{bannerTitle(name, photo)}</strong>
          <span className="label">
            {photo
              ? 'It replaces the catalog picture once you create the ingredient.'
              : 'Drop a photo below to use your own instead.'}
          </span>
        </div>
      </div>
      <PictureDropZone
        subject="picture"
        hasPicture={photo !== null}
        removeLabel="Remove your photo and use the catalog picture"
        onPick={(file) => void pickPhoto(file)}
        onRemove={() => onPhoto(null)}
      />
      {photoError && (
        <p className="field-error" role="alert">
          {photoError}
        </p>
      )}
    </>
  )
}

// A vendor added along with the ingredient: its name and delivery days.
function NewVendorFields({
  name,
  onName,
  days,
  onDays,
}: {
  name: string
  onName: (name: string) => void
  days: number[]
  onDays: (days: number[]) => void
}) {
  function toggleDay(day: number) {
    onDays(days.includes(day) ? days.filter((d) => d !== day) : [...days, day].sort())
  }

  return (
    <>
      <TextField label="Vendor name" placeholder="e.g. Sysco" value={name} onChange={onName} />
      <fieldset className="field">
        <legend className="field-label">Delivers on</legend>
        <div className="field-row">
          {WEEKDAYS.map((label, day) => (
            <label key={label} className="checkbox">
              <input type="checkbox" checked={days.includes(day)} onChange={() => toggleDay(day)} />
              {label}
            </label>
          ))}
        </div>
      </fieldset>
    </>
  )
}

// Creates a missing ingredient without leaving the recipe. Only the name and unit are needed;
// the vendor and pack (what one pack holds and costs) give the recipe its cost. The banner shows
// the catalog picture for the name as it is typed (lib/food.ts), or a neutral letter when nothing
// matches; an uploaded photo replaces it and is kept with the ingredient on Create.
export function NewIngredientDialog({
  name: initialName,
  groups,
  onCreated,
  onClose,
}: {
  name: string
  groups: UnitGroup[]
  onCreated: (ingredient: IngredientRef) => void
  onClose: () => void
}) {
  const [name, setName] = useState(initialName)
  const [unit, setUnit] = useState('g')
  const [vendors, setVendors] = useState<ApiVendor[]>([])
  const [vendorId, setVendorId] = useState('')
  const [vendorName, setVendorName] = useState('')
  const [deliveryDays, setDeliveryDays] = useState<number[]>([])
  const [packSize, setPackSize] = useState('')
  const [packUnit, setPackUnit] = useState('')
  const [packPrice, setPackPrice] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  // An uploaded photo replacing the catalog picture; kept only once the ingredient is created.
  const [photo, setPhoto] = useState<string | null>(null)

  useEffect(() => {
    listVendors()
      .then(setVendors)
      .catch(() => setVendors([]))
  }, [])

  const kindUnits = groups.find((g) => g.units.includes(unit))?.units ?? [unit]
  const chosenPackUnit = kindUnits.includes(packUnit) ? packUnit : unit
  const unitOptions = groups.flatMap((g) =>
    g.units.map((u) => ({ value: u, label: `${u} (${g.kind})` })),
  )
  const incompleteVendor =
    vendorId === NEW_VENDOR && (vendorName.trim() === '' || deliveryDays.length === 0)

  async function create() {
    setSaving(true)
    setError(null)
    try {
      let vendor: string | null = vendorId === '' ? null : vendorId
      if (vendorId === NEW_VENDOR) {
        const created = await createVendor({
          name: vendorName.trim(),
          delivery_weekdays: deliveryDays,
        })
        setVendors((list) => [...list, created])
        setVendorId(created.id)
        vendor = created.id
      }
      const ingredient = await createIngredient({
        name: name.trim(),
        base_unit: unit,
        vendor_id: vendor,
        pack_size: packSize.trim() || null,
        pack_unit: packSize.trim() ? chosenPackUnit : null,
        pack_price: packPrice.trim() || null,
      })
      // Kept in this browser until the API stores pictures (#192); same key as the Vendors page.
      if (photo) savePicture(ingredientPictureKey(ingredient.name), photo)
      onCreated(refFromIngredient(ingredient))
    } catch (e) {
      // RecipeApiError (ingredients) and the vendors client's Error both carry a message for the user.
      setError(e instanceof Error ? e.message : 'Could not create the ingredient. Try again.')
      setSaving(false)
    }
  }

  return (
    <Dialog
      open
      width={520}
      title="New ingredient"
      onClose={onClose}
      actions={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button
            variant="primary"
            disabled={saving || name.trim() === '' || incompleteVendor}
            onClick={() => void create()}
          >
            Create ingredient
          </Button>
        </>
      }
    >
      {error && (
        <p className="field-error" role="alert">
          {error}
        </p>
      )}
      <TextField label="Name" value={name} onChange={setName} />
      <IngredientPhoto name={name} photo={photo} onPhoto={setPhoto} />
      <Select
        label="Measured in"
        help="Recipes can use any unit of the same kind: an ingredient measured in g also takes kg, oz or lb."
        value={unit}
        options={unitOptions}
        onChange={setUnit}
      />
      <Select
        label="Vendor (optional)"
        value={vendorId}
        options={[
          { value: '', label: 'No vendor yet' },
          ...vendors.map((v) => ({ value: v.id, label: v.name })),
          { value: NEW_VENDOR, label: 'New vendor…' },
        ]}
        onChange={setVendorId}
      />
      {vendorId === NEW_VENDOR && (
        <NewVendorFields
          name={vendorName}
          onName={setVendorName}
          days={deliveryDays}
          onDays={setDeliveryDays}
        />
      )}
      <div className="field-row">
        <NumberField
          className="grow"
          label="Pack holds (optional)"
          placeholder="e.g. 5"
          value={packSize}
          onChange={setPackSize}
        />
        <Select
          className="w-100"
          label="Unit"
          value={chosenPackUnit}
          options={kindUnits.map((u) => ({ value: u, label: u }))}
          onChange={setPackUnit}
        />
        <NumberField
          className="grow"
          label="Pack price (optional)"
          unit="$"
          placeholder="0.00"
          value={packPrice}
          onChange={setPackPrice}
        />
      </div>
    </Dialog>
  )
}
