// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useState } from 'react'
import { getRestaurant } from '../../api/restaurant'
import { listVendors } from '../../api/vendors'
import { NAME_REMINDER, STEP_TEXT, type SetupStepId } from '../../lib/setupSteps'
import { describeGap, type MenuGap } from './useMenuGap'

// For each setup check: undefined while loading, null when the user can't see it (not allowed,
// the page is off, or offline), so the step is left out rather than shown wrong.
type Check<T> = T | null | undefined

export type SetupStatus = {
  toastConnected: Check<boolean>
  addressAdded: Check<boolean>
  vendorCount: Check<number>
}

// Reads what a new restaurant still has to set up, in one request for the restaurant's details
// (which every member can read). Only the owner connects Toast and enters the address, so
// useSetup leaves those steps out of a kitchen manager's checklist; Home still needs to know
// whether Toast is connected for everyone, to tell example numbers from real ones.
// A user without a restaurant yet (restaurantId null) has nothing set up, and nothing is read
// until the restaurant is added.
export function useSetupStatus({
  owner,
  vendorsEnabled,
  restaurantId,
}: {
  owner: boolean
  vendorsEnabled: boolean
  restaurantId: string | null | undefined
}): SetupStatus {
  const [toastConnected, setToastConnected] = useState<Check<boolean>>(undefined)
  const [addressAdded, setAddressAdded] = useState<Check<boolean>>(undefined)
  const [vendorCount, setVendorCount] = useState<Check<number>>(undefined)

  useEffect(() => {
    if (restaurantId === null) return
    let cancelled = false
    const settle = <T>(set: (value: Check<T>) => void) => ({
      ok: (value: T) => {
        if (!cancelled) set(value)
      },
      fail: () => {
        if (!cancelled) set(null)
      },
    })
    const toast = settle(setToastConnected)
    const address = settle(setAddressAdded)
    getRestaurant().then(
      (restaurant) => {
        toast.ok(restaurant.pos_connected === true)
        address.ok(restaurant.address !== null)
      },
      () => {
        toast.fail()
        address.fail()
      },
    )
    if (vendorsEnabled) {
      const vendors = settle(setVendorCount)
      listVendors().then((list) => vendors.ok(list.length), vendors.fail)
    }
    return () => {
      cancelled = true
    }
  }, [owner, vendorsEnabled, restaurantId])

  if (restaurantId === null) {
    return {
      toastConnected: false,
      addressAdded: owner ? false : null,
      vendorCount: vendorsEnabled ? 0 : null,
    }
  }
  return {
    toastConnected,
    addressAdded: owner ? addressAdded : null,
    vendorCount: vendorsEnabled ? vendorCount : null,
  }
}

export type SetupStep = {
  id: SetupStepId
  title: string
  detail: string
  done: boolean
  action: string // the button that does the step
}

// The steps in the order a new restaurant does them, or undefined while any is still loading
// (so the card appears once, complete, instead of filling in step by step).
export function setupSteps(
  status: SetupStatus,
  menu: MenuGap | null | undefined,
  name: Check<boolean>,
): SetupStep[] | undefined {
  const { toastConnected, addressAdded, vendorCount } = status
  if ([toastConnected, addressAdded, vendorCount, menu, name].includes(undefined)) return undefined
  const steps: (SetupStep | null)[] = [
    toastConnected == null
      ? null
      : {
          id: 'toast',
          title: STEP_TEXT.toast.reminder,
          detail: toastConnected
            ? 'Your sales come in from Toast'
            : 'POWR reads your sales from Toast to forecast what you use',
          done: toastConnected,
          action: 'Connect Toast',
        },
    addressAdded == null
      ? null
      : {
          id: 'address',
          title: STEP_TEXT.address.reminder,
          detail: addressAdded
            ? 'Vendors know where to deliver'
            : 'The marketplace shows the vendors that deliver to you',
          done: addressAdded,
          action: 'Add address',
        },
    menu == null ? null : menuStep(menu),
    vendorCount == null
      ? null
      : {
          id: 'vendors',
          title: STEP_TEXT.vendors.reminder,
          detail:
            vendorCount > 0
              ? `${vendorCount} ${vendorCount === 1 ? 'vendor' : 'vendors'} added`
              : 'Who you buy from, so POWR can suggest orders',
          done: vendorCount > 0,
          action: 'Add vendors',
        },
    name == null
      ? null
      : {
          id: 'name',
          title: NAME_REMINDER,
          detail: name ? 'POWR greets you by name' : 'So POWR can greet you',
          done: name,
          action: 'Add name',
        },
  ]
  return steps.filter((step): step is SetupStep => step !== null)
}

function menuStep(menu: MenuGap): SetupStep {
  const done = menu.total > 0 && menu.unmapped === 0
  let detail = 'Every dish counts in the forecast'
  if (menu.total === 0) detail = 'Your dishes come in from Toast, then you say what goes into each'
  else if (!done)
    detail = `${menu.unmapped} menu ${menu.unmapped === 1 ? 'item' : 'items'} not mapped. ${describeGap(menu)}`
  return { id: 'menu', title: 'Map your menu', detail, done, action: 'Map menu' }
}
