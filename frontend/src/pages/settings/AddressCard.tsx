// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useRef, useState, type ReactNode } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { CheckCircle, MapPin } from '@phosphor-icons/react'
import { getRestaurant, type Address } from '../../api/restaurant'
import { Skeleton } from '../../components/Skeleton'
import { AddressForm } from './AddressForm'

function formatAddress(address: Address): string {
  const street = [address.address_line1, address.address_line2].filter(Boolean).join(', ')
  return `${street}, ${address.city}, ${address.region} ${address.postal_code}`
}

const EASE = [0.22, 1, 0.36, 1] as const

// The restaurant's address (issue #186): the vendor marketplace shows the vendors that deliver to it.
// Only the owner changes it, like the other restaurant-wide settings. "Add address" opens the
// form inside this card, which grows to fit it and closes again with the saved address.
// startEditing opens the form at once (the marketplace's "Open Restaurant details" link).
export function AddressCard({
  canEdit,
  startEditing = false,
}: {
  canEdit: boolean
  startEditing?: boolean
}) {
  // undefined while loading; 'error' when it could not be loaded, which must not look like "Not added"
  const [address, setAddress] = useState<Address | null | 'error' | undefined>(undefined)
  const [editing, setEditing] = useState(startEditing && canEdit)
  const [justSaved, setJustSaved] = useState(false)
  const card = useRef<HTMLElement>(null)

  useEffect(() => {
    let active = true
    getRestaurant()
      .then((restaurant) => {
        if (active) setAddress(restaurant.address)
      })
      .catch(() => {
        if (active) setAddress('error')
      })
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    if (startEditing) card.current?.scrollIntoView?.({ block: 'center' })
  }, [startEditing])

  let text: ReactNode
  if (address === undefined)
    text = (
      <>
        <span className="visually-hidden">Loading…</span>
        <Skeleton width={220} />
      </>
    )
  else if (address === 'error')
    text = (
      <span className="st-empty">Couldn't load the address. Refresh the page to try again.</span>
    )
  else if (address === null) text = <span className="st-empty">Not added</span>
  else text = formatAddress(address)

  const canOpen = canEdit && !editing && address !== undefined && address !== 'error'
  return (
    <section ref={card} className="card st-card" aria-labelledby="st-address">
      <header className="st-card-head">
        <div className="st-address-title">
          <h2 id="st-address">Delivery address</h2>
          <AnimatePresence>
            {justSaved && (
              <motion.span
                className="st-saved"
                initial={{ opacity: 0, scale: 0.6 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0 }}
                transition={{ type: 'spring', stiffness: 520, damping: 20 }}
              >
                <CheckCircle size={16} weight="fill" aria-hidden="true" /> Saved
              </motion.span>
            )}
          </AnimatePresence>
        </div>
        {canOpen && (
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => {
              setJustSaved(false)
              setEditing(true)
            }}
          >
            <MapPin size={18} aria-hidden="true" /> {address ? 'Edit address' : 'Add address'}
          </button>
        )}
      </header>

      <AnimatePresence initial={false} mode="wait">
        {editing ? (
          <motion.div
            key="form"
            className="st-address-edit"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.35, ease: EASE }}
          >
            <p className="label st-address-help">
              Where vendors deliver your orders. The vendor marketplace shows the vendors that
              deliver to its postal code.
            </p>
            <AddressForm
              onCancel={() => setEditing(false)}
              onSaved={(saved) => {
                setAddress(saved)
                setEditing(false)
                setJustSaved(true)
              }}
            />
          </motion.div>
        ) : (
          <motion.div
            key="view"
            className="st-address-view"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.3, ease: EASE }}
          >
            <motion.span
              key={justSaved ? 'saved' : 'still'}
              className={`st-address-pin${address ? ' set' : ''}`}
              initial={justSaved ? { y: -14, opacity: 0 } : false}
              animate={{ y: 0, opacity: 1 }}
              transition={{ type: 'spring', stiffness: 420, damping: 14 }}
              aria-hidden="true"
            >
              <MapPin size={22} weight="duotone" />
            </motion.span>
            <p className="st-address">
              {text}
              <span className="label">
                The vendor marketplace shows the vendors that deliver here.
                {!canEdit && ' Only the owner can change it.'}
              </span>
            </p>
          </motion.div>
        )}
      </AnimatePresence>
    </section>
  )
}
