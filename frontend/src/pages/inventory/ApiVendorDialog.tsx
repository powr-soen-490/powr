// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// Edits a vendor saved on the server (issue #186), with the fields the server keeps: contact,
// delivery days, order cutoff and order minimum. A vendor added from the marketplace arrives
// without a cutoff (and sometimes without a minimum), so this is where Marco fills them in.
// VendorDialog still edits the mockup's sample vendors.

import { useState } from 'react'
import { Button } from '../../components/Button'
import { Dialog } from '../../components/Dialog'
import { NumberField, TextField } from '../../components/fields'
import { needsDetails, updateVendor, type ApiVendor } from '../../api/vendors'

const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
const CUTOFF = /^([01]\d|2[0-3]):[0-5]\d$/
const MONEY = /^\d+(\.\d{1,2})?$/

type Errors = { name?: string; days?: string; cutoff?: string; minimum?: string; save?: string }

export function ApiVendorDialog({
  vendor,
  onSaved,
  onClose,
}: {
  vendor: ApiVendor
  onSaved: (vendor: ApiVendor) => void
  onClose: () => void
}) {
  const [name, setName] = useState(vendor.name)
  const [phone, setPhone] = useState(vendor.contact_phone ?? '')
  const [email, setEmail] = useState(vendor.contact_email ?? '')
  const [days, setDays] = useState<Set<number>>(new Set(vendor.delivery_weekdays))
  const [cutoff, setCutoff] = useState(vendor.order_cutoff_time ?? '')
  const [minimum, setMinimum] = useState(vendor.order_minimum_amount ?? '')
  const [errors, setErrors] = useState<Errors>({})
  const [saving, setSaving] = useState(false)

  function toggleDay(day: number) {
    setDays((current) => {
      const next = new Set(current)
      if (next.has(day)) next.delete(day)
      else next.add(day)
      return next
    })
  }

  function check(): Errors {
    const found: Errors = {}
    if (!name.trim()) found.name = 'Enter the vendor name.'
    if (days.size === 0) found.days = 'Choose at least one delivery day.'
    if (cutoff.trim() && !CUTOFF.test(cutoff.trim())) found.cutoff = 'Enter a time like 14:00.'
    if (minimum.trim() && !MONEY.test(minimum.trim()))
      found.minimum = 'Enter an amount like 250 or 250.00.'
    return found
  }

  async function save() {
    const found = check()
    setErrors(found)
    if (Object.keys(found).length > 0) return
    setSaving(true)
    try {
      onSaved(
        await updateVendor(vendor.id, {
          name: name.trim(),
          contact_phone: phone.trim() || null,
          contact_email: email.trim() || null,
          delivery_weekdays: [...days].sort((a, b) => a - b),
          order_cutoff_time: cutoff.trim() || null,
          order_minimum_amount: minimum.trim() || null,
        }),
      )
    } catch (error) {
      setErrors({
        save: error instanceof Error ? error.message : 'Could not save the vendor. Try again.',
      })
    } finally {
      setSaving(false)
    }
  }

  return (
    <Dialog
      open
      width={560}
      title={`Edit ${vendor.name}`}
      onClose={onClose}
      actions={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" disabled={saving} onClick={() => void save()}>
            {saving ? 'Saving…' : 'Save vendor'}
          </Button>
        </>
      }
    >
      {needsDetails(vendor) && (
        <p className="field-help">
          Added from the marketplace. Add the order minimum and cutoff time before ordering from
          this vendor.
        </p>
      )}
      {errors.save && (
        <div className="field-error" role="alert">
          {errors.save}
        </div>
      )}
      <TextField label="Vendor name" value={name} onChange={setName} error={errors.name} />
      <div className="field-row">
        <TextField className="grow" label="Phone" type="tel" value={phone} onChange={setPhone} />
        <TextField className="grow" label="Email" type="email" value={email} onChange={setEmail} />
      </div>
      <fieldset className="field">
        <legend className="field-label">Delivery days</legend>
        <div className="field-row day-picker">
          {DAYS.map((day, index) => (
            <label key={day} className="checkbox">
              <input type="checkbox" checked={days.has(index)} onChange={() => toggleDay(index)} />
              {day}
            </label>
          ))}
        </div>
        {errors.days && <div className="field-error">{errors.days}</div>}
      </fieldset>
      <div className="field-row">
        <TextField
          className="grow"
          label="Order cutoff time"
          placeholder="14:00"
          value={cutoff}
          onChange={setCutoff}
          help="The latest time to order for the next delivery (24-hour clock)"
          error={errors.cutoff}
        />
        <NumberField
          className="grow"
          label="Order minimum"
          unit="$"
          placeholder="250"
          value={minimum}
          onChange={setMinimum}
          error={errors.minimum}
        />
      </div>
    </Dialog>
  )
}
