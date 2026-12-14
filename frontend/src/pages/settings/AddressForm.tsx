// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// The restaurant's address form (issue #186), opened inside the Delivery address card in
// Settings. The vendor marketplace shows the vendors that deliver to its postal code.

import { useEffect, useState } from 'react'
import { Button } from '../../components/Button'
import { Select, TextField } from '../../components/fields'
import { useToast } from '../../components/Toast'
import {
  RestaurantApiError,
  getRestaurant,
  listCountries,
  saveAddress,
  type Address,
  type Country,
} from '../../api/restaurant'
import { LoadingRegion, SkeletonText } from '../../components/Skeleton'
import { Alert } from '../../components/Alert'

type Field = keyof Address
type FieldErrors = Partial<Record<Field, string>>

const EMPTY: Address = {
  address_line1: '',
  address_line2: '',
  city: '',
  region: '',
  postal_code: '',
  country: 'US',
}

const REQUIRED: [Field, string][] = [
  ['address_line1', 'Enter the street address.'],
  ['city', 'Enter the city.'],
  ['region', 'Choose one from the list.'],
  ['postal_code', 'Enter the postal code.'],
]

function errorMessage(error: unknown): string {
  return error instanceof RestaurantApiError ? error.message : 'Something went wrong. Try again.'
}

// The server names the field first ("postal_code: Enter a 5-digit ZIP code, like 33431."), so
// the message can be shown under that field. Anything else is shown at the top.
function fieldError(message: string): [Field, string] | null {
  const match = /^(\w+): (.+)$/.exec(message)
  if (match && match[1] in EMPTY) return [match[1] as Field, match[2]]
  return null
}

type FieldsProps = {
  form: Address
  countries: Country[]
  errors: FieldErrors
  onChange: (field: Field, value: string) => void
}

// The address fields. The country comes first: the state list, the postal code's label and its
// example all depend on it.
function AddressFields({ form, countries, errors, onChange }: FieldsProps) {
  const country = countries.find((c) => c.code === form.country)
  return (
    <>
      <Select
        className="address-country"
        label="Country"
        value={form.country}
        options={countries.map((c) => ({ value: c.code, label: c.name }))}
        onChange={(value) => onChange('country', value)}
        error={errors.country}
      />
      <TextField
        className="address-street"
        label="Street address"
        placeholder="123 Main Street"
        value={form.address_line1}
        onChange={(value) => onChange('address_line1', value)}
        error={errors.address_line1}
      />
      <TextField
        label="Suite or unit (optional)"
        value={form.address_line2 ?? ''}
        onChange={(value) => onChange('address_line2', value)}
        error={errors.address_line2}
      />
      <TextField
        label="City"
        value={form.city}
        onChange={(value) => onChange('city', value)}
        error={errors.city}
      />
      <Select
        label={country?.region_label ?? 'State'}
        value={form.region}
        options={[
          { value: '', label: 'Choose…' },
          ...(country?.regions ?? []).map((r) => ({ value: r.code, label: r.name })),
        ]}
        onChange={(value) => onChange('region', value)}
        error={errors.region}
      />
      <TextField
        label={country?.postal_label ?? 'Postal code'}
        placeholder={form.country === 'CA' ? 'H3A 0G4' : '33431'}
        value={form.postal_code}
        onChange={(value) => onChange('postal_code', value)}
        error={errors.postal_code}
      />
    </>
  )
}

export function AddressForm({
  onSaved,
  onCancel,
  cancelLabel = 'Cancel',
}: {
  // Called with the address as the server stored it (e.g. "H3A 0G4").
  onSaved: (address: Address) => void
  onCancel: () => void
  cancelLabel?: string // "Do this later" in the setup flow
}) {
  const { showToast } = useToast()
  const [countries, setCountries] = useState<Country[]>([])
  const [form, setForm] = useState<Address>(EMPTY)
  const [errors, setErrors] = useState<FieldErrors>({})
  const [pageError, setPageError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  // Set when the saved address could not be loaded. The form stays hidden then, so an empty
  // form can never be saved over the real address the user could not see.
  const [loadError, setLoadError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    let cancelled = false
    Promise.all([getRestaurant(), listCountries()])
      .then(([restaurant, allCountries]) => {
        if (cancelled) return
        setCountries(allCountries)
        if (restaurant.address) {
          setForm({ ...restaurant.address, address_line2: restaurant.address.address_line2 ?? '' })
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) setLoadError(errorMessage(error))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [attempt])

  function retry() {
    setLoadError(null)
    setLoading(true)
    setAttempt((n) => n + 1)
  }

  function update(field: Field, value: string) {
    setForm((current) => ({
      ...current,
      [field]: value,
      // A state or province only makes sense within its country
      ...(field === 'country' ? { region: '' } : {}),
    }))
    setErrors((current) => ({ ...current, [field]: undefined }))
  }

  async function save() {
    const missing: FieldErrors = {}
    for (const [field, message] of REQUIRED) {
      if (!String(form[field] ?? '').trim()) missing[field] = message
    }
    setErrors(missing)
    setPageError(null)
    if (Object.keys(missing).length > 0) return

    setSaving(true)
    try {
      const saved = await saveAddress({
        ...form,
        address_line2: form.address_line2?.trim() || null,
      })
      if (saved.address) {
        // Shows the postal code and state the way the server stored them (e.g. H3A 0G4)
        setForm({ ...saved.address, address_line2: saved.address.address_line2 ?? '' })
      }
      showToast('Address saved')
      if (saved.address) onSaved(saved.address)
    } catch (error) {
      const message = errorMessage(error)
      const onField = fieldError(message)
      if (onField) setErrors({ [onField[0]]: onField[1] })
      else setPageError(message)
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return (
      <LoadingRegion label="Loading…">
        <SkeletonText lines={4} width="min(420px, 100%)" />
      </LoadingRegion>
    )
  }
  if (loadError) {
    return (
      <div className="address-load-error" role="alert">
        <p className="field-error">Couldn't load your address. {loadError}</p>
        <Button onClick={retry}>Try again</Button>
      </div>
    )
  }
  return (
    <form
      className="address-form"
      onSubmit={(event) => {
        event.preventDefault()
        void save()
      }}
    >
      {pageError && (
        <div className="address-wide">
          <Alert title="Something went wrong.">{pageError}</Alert>
        </div>
      )}
      <AddressFields form={form} countries={countries} errors={errors} onChange={update} />
      <div className="address-actions">
        <Button variant="secondary" onClick={onCancel}>
          {cancelLabel}
        </Button>
        <Button variant="primary" type="submit" disabled={saving}>
          {saving ? 'Saving…' : 'Save address'}
        </Button>
      </div>
    </form>
  )
}
