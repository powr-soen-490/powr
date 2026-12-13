// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import { Button } from '../../components/Button'
import { Dialog } from '../../components/Dialog'
import { FoodPicture } from '../../components/FoodPicture'
import { PictureDropZone } from '../../components/PictureDropZone'
import { NumberField, Select, TextField } from '../../components/fields'
import { foodFor } from '../../lib/food'
import {
  ingredientPictureKey,
  PictureError,
  readPicture,
  savePicture,
  squarePicture,
} from '../../lib/pictures'
import { isIncomplete } from '../../mocks/helpers'
import type { InventoryItem, Vendor } from '../../mocks/types'

const text = (n: number | null) => (n === null ? '' : String(n))
const num = (s: string) => (s.trim() === '' || Number.isNaN(Number(s)) ? null : Number(s))

export function ItemDialog({
  item,
  vendors,
  onSave,
  onClose,
}: {
  item: InventoryItem
  vendors: Vendor[]
  onSave: (item: InventoryItem) => void
  onClose: () => void
}) {
  const [vendorId, setVendorId] = useState(item.vendorId ?? '')
  const [packName, setPackName] = useState(item.packName ?? '')
  const [packSize, setPackSize] = useState(text(item.packSize))
  const [packPrice, setPackPrice] = useState(text(item.packPrice))
  const [orderMin, setOrderMin] = useState(text(item.orderMinPacks))
  const [leadTime, setLeadTime] = useState(text(item.leadTimeDays))
  const [active, setActive] = useState(item.active)
  // The picture chosen in this dialog; it is only kept when the item is saved.
  const [picture, setPicture] = useState(() => readPicture(ingredientPictureKey(item.name)))
  const [pictureError, setPictureError] = useState<string | null>(null)
  const food = foodFor(item.name)

  async function choosePicture(file: File) {
    setPictureError(null)
    try {
      setPicture(await squarePicture(file, 128))
    } catch (problem) {
      setPictureError(
        problem instanceof PictureError
          ? problem.message
          : 'That picture could not be opened. Try a JPG or PNG.',
      )
    }
  }

  function save() {
    const key = ingredientPictureKey(item.name)
    if (picture !== readPicture(key) && !savePicture(key, picture)) {
      setPictureError('This browser has no room left to keep the picture.')
      return
    }
    onSave({
      ...item,
      vendorId: vendorId || null,
      packName: packName.trim() || null,
      packSize: num(packSize),
      packPrice: num(packPrice),
      orderMinPacks: num(orderMin),
      leadTimeDays: num(leadTime),
      active,
    })
  }

  const packs = `${packName.trim() || 'pack'}s`
  return (
    <Dialog
      open
      width={560}
      title={`${isIncomplete(item) ? 'Complete' : 'Edit'} ${item.name}`}
      onClose={onClose}
      actions={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" onClick={save}>
            Save item
          </Button>
        </>
      }
    >
      <div className="item-picture">
        <FoodPicture
          name={item.name}
          picture={picture}
          className={`picture-preview ${food.kind}`}
        />
        <PictureDropZone
          subject="picture"
          hasPicture={Boolean(picture)}
          removeLabel="Remove picture"
          onPick={(file) => void choosePicture(file)}
          onRemove={() => setPicture(null)}
        />
      </div>
      {pictureError && (
        <p role="alert" className="field-error item-picture-error">
          {pictureError}
        </p>
      )}
      <Select
        label="Preferred vendor"
        value={vendorId}
        options={[
          { value: '', label: 'Choose a vendor' },
          ...vendors.map((v) => ({ value: v.id, label: v.name })),
        ]}
        onChange={setVendorId}
      />
      <div className="field-row">
        <TextField
          className="grow"
          label="Pack description"
          placeholder="e.g. Case of 6 x 1 kg"
          value={packName}
          onChange={setPackName}
        />
        <NumberField
          className="grow"
          label="Pack size"
          unit={item.stockUnit}
          placeholder="0"
          value={packSize}
          onChange={setPackSize}
        />
      </div>
      <div className="field-row">
        <NumberField
          className="grow"
          label="Price per pack"
          unit="USD"
          placeholder="0.00"
          value={packPrice}
          onChange={setPackPrice}
        />
        <NumberField
          className="grow"
          label="Order minimum"
          unit={packs}
          placeholder="0"
          value={orderMin}
          onChange={setOrderMin}
        />
      </div>
      <NumberField
        label="Lead time"
        unit="days"
        placeholder="0"
        value={leadTime}
        onChange={setLeadTime}
        help="Days from placing an order to delivery."
      />
      <label className="checkbox">
        <input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} />
        Active: include this item in forecasts and orders
      </label>
    </Dialog>
  )
}
