// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// "Add to my vendors" (issue #186): Marco ticks the products he wants and says which of his
// ingredients each one is for. An ingredient with the same name and the same way of measuring
// (weight, volume or count) is chosen for him; otherwise he picks one or creates it here.

import { useEffect, useState } from 'react'
import { Badge } from '../../components/Badge'
import { Button } from '../../components/Button'
import { Dialog } from '../../components/Dialog'
import { Select } from '../../components/fields'
import {
  addToMyVendors,
  listMatchingIngredients,
  MarketplaceApiError,
  type AddToMyVendorsResult,
  type MarketplaceVendor,
  type UnitKind,
} from '../../api/marketplace'
import { RecipeApiError, searchIngredients, type Ingredient } from '../../api/recipes'
import { listVendorItems } from '../../api/vendors'
import { formatMoney, matchingIngredient } from './format'
import { LoadingRegion, SkeletonRows } from '../../components/Skeleton'

// Value of the ingredient choice that creates a new ingredient named like the product
export const NEW_INGREDIENT = '__new__'

const MEASURED_BY: Record<UnitKind, string> = { mass: 'weight', volume: 'volume', count: 'count' }

type Row = { checked: boolean; ingredient: string } // ingredient: an id, NEW_INGREDIENT or ''

function errorMessage(error: unknown): string {
  if (error instanceof MarketplaceApiError || error instanceof RecipeApiError) return error.message
  return error instanceof Error ? error.message : 'Something went wrong. Try again.'
}

async function loadIngredients(vendor: MarketplaceVendor): Promise<Ingredient[]> {
  // The plain list stops at 50, so the ingredients named like the vendor's products come from
  // their own request: two requests in all, however many products the vendor sells.
  const lists = await Promise.all([searchIngredients(''), listMatchingIngredients(vendor.id)])
  const byId = new Map(lists.flat().map((i) => [i.id, i]))
  return [...byId.values()].sort((a, b) => a.name.localeCompare(b.name))
}

export function AddToMyVendorsDialog({
  vendor,
  preselectProductId,
  onClose,
  onAdded,
}: {
  vendor: MarketplaceVendor
  preselectProductId?: string // opened from a row of the comparison
  onClose: () => void
  onAdded: (result: AddToMyVendorsResult) => void
}) {
  const [ingredients, setIngredients] = useState<Ingredient[] | null>(null)
  const [alreadyAdded, setAlreadyAdded] = useState<Set<string>>(new Set())
  const [rows, setRows] = useState<Record<string, Row>>({})
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    let cancelled = false
    Promise.all([
      loadIngredients(vendor),
      vendor.my_vendor_id ? listVendorItems(vendor.my_vendor_id) : Promise.resolve([]),
    ])
      .then(([found, myItems]) => {
        if (cancelled) return
        const added = new Set(
          myItems.map((i) => i.marketplace_product_id).filter((id): id is string => id !== null),
        )
        setIngredients(found)
        setAlreadyAdded(added)
        setRows(
          Object.fromEntries(
            vendor.products.map((p) => [
              p.id,
              {
                checked: p.id === preselectProductId && !added.has(p.id),
                ingredient: matchingIngredient(p, found)?.id ?? '',
              },
            ]),
          ),
        )
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(errorMessage(err))
      })
    return () => {
      cancelled = true
    }
  }, [vendor, preselectProductId])

  const addable = vendor.products.filter((p) => !alreadyAdded.has(p.id))
  const chosen = addable.filter((p) => rows[p.id]?.checked)
  const missingIngredient = chosen.some((p) => !rows[p.id]?.ingredient)

  function setRow(productId: string, change: Partial<Row>) {
    setRows((current) => ({ ...current, [productId]: { ...current[productId], ...change } }))
  }

  function checkAll(checked: boolean) {
    setRows((current) =>
      Object.fromEntries(
        Object.entries(current).map(([id, row]) => [
          id,
          { ...row, checked: checked && !alreadyAdded.has(id) },
        ]),
      ),
    )
  }

  async function add() {
    setSaving(true)
    setError(null)
    try {
      // A new ingredient is left to the backend, which adds it together with the vendor
      const choices = chosen.map((product) => {
        const ingredient = rows[product.id].ingredient
        return ingredient === NEW_INGREDIENT
          ? { marketplace_product_id: product.id }
          : { marketplace_product_id: product.id, ingredient_id: ingredient }
      })
      onAdded(await addToMyVendors(vendor.id, choices))
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Dialog
      open
      width={760}
      title={`Add ${vendor.name} to my vendors`}
      onClose={onClose}
      actions={
        <>
          <span className="caption add-count">
            {chosen.length} of {addable.length} selected
          </span>
          <Button onClick={onClose}>Cancel</Button>
          <Button
            variant="primary"
            disabled={saving || chosen.length === 0 || missingIngredient}
            onClick={() => void add()}
          >
            {saving ? 'Adding…' : `Add ${chosen.length} product${chosen.length === 1 ? '' : 's'}`}
          </Button>
        </>
      }
    >
      <p className="add-intro">
        Choose the products you buy from {vendor.name}, and which of your ingredients each one is
        for. You can add the order minimum and cutoff time afterwards on the My vendors tab.
      </p>
      {error && (
        <div className="field-error" role="alert">
          {error}
        </div>
      )}
      {ingredients === null ? (
        !error && (
          <LoadingRegion label="Loading your ingredients…">
            <SkeletonRows rows={4} />
          </LoadingRegion>
        )
      ) : (
        <>
          <div className="field-row add-bulk">
            <Button size="sm" onClick={() => checkAll(true)} disabled={addable.length === 0}>
              Select all
            </Button>
            <Button size="sm" onClick={() => checkAll(false)} disabled={chosen.length === 0}>
              Deselect all
            </Button>
          </div>
          <ul className="add-products">
            {vendor.products.map((product) => {
              const row = rows[product.id] ?? { checked: false, ingredient: '' }
              const already = alreadyAdded.has(product.id)
              const sameKind = ingredients.filter((i) => i.kind === product.kind)
              return (
                <li key={product.id} className={already ? 'already' : undefined}>
                  <label className="checkbox">
                    <input
                      type="checkbox"
                      checked={row.checked}
                      disabled={already}
                      onChange={(e) => setRow(product.id, { checked: e.target.checked })}
                    />
                    <span>
                      <span className="strong">{product.product_name}</span>
                      <span className="caption">
                        {' '}
                        · {product.pack_description} · {formatMoney(product.price_per_pack)} (
                        {formatMoney(product.price_per_unit)} / {product.unit})
                      </span>
                    </span>
                  </label>
                  {already ? (
                    <Badge tone="success">Already added</Badge>
                  ) : (
                    row.checked && (
                      <Select
                        compact
                        className="add-ingredient"
                        label={`My ingredient for ${product.product_name}`}
                        hideLabel
                        value={row.ingredient}
                        error={
                          row.ingredient
                            ? undefined
                            : `Choose an ingredient measured by ${MEASURED_BY[product.kind]}`
                        }
                        options={[
                          { value: '', label: 'Choose an ingredient…' },
                          {
                            value: NEW_INGREDIENT,
                            label: `New ingredient: ${product.ingredient_name}`,
                          },
                          ...sameKind.map((i) => ({ value: i.id, label: i.name })),
                        ]}
                        onChange={(value) => setRow(product.id, { ingredient: value })}
                      />
                    )
                  )}
                </li>
              )
            })}
          </ul>
        </>
      )}
    </Dialog>
  )
}
