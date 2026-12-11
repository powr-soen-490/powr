// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { AnimatePresence, motion } from 'motion/react'
import { useFlags, useFlagsmithLoading } from '@flagsmith/flagsmith/react'
import { logout, type AuthUser } from '../../api/auth'
import AuthLayout from '../../components/auth/AuthLayout'
import { SetupSteps, type StepState } from '../../components/auth/SetupSteps'
import { PowrLoader } from '../../components/PowrLoader'
import { ToastProvider } from '../../components/Toast'
import { APP_PATH } from '../../lib/routes'
import { markSetupFinished } from '../../lib/setupProgress'
import { FLOW_STEPS, panelNumber, STEP_TEXT, type FlowStep } from '../../lib/setupSteps'
import { useSetupStatus, type SetupStatus } from '../home/useSetupStatus'
import { AddressForm } from '../settings/AddressForm'
import { AlreadyDone, RestaurantStep, ToastStep, VendorStep } from './SetupForms'
import { SetupFinish } from './SetupFinish'
import './SetupFlow.css'

// Steps the owner can do here: a step is left out when its status can't be read.
function availableSteps(status: SetupStatus): FlowStep[] {
  return FLOW_STEPS.filter((step) => {
    if (step === 'toast') return status.toastConnected !== null
    if (step === 'address') return status.addressAdded !== null
    if (step === 'vendors') return status.vendorCount !== null
    return true
  })
}

function doneBefore(step: FlowStep, status: SetupStatus, user: AuthUser): boolean {
  if (step === 'restaurant') return user.restaurant_id !== null
  if (step === 'toast') return status.toastConnected === true
  if (step === 'address') return status.addressAdded === true
  return (status.vendorCount ?? 0) > 0
}

function readOpening(state: unknown): FlowStep | null {
  const step = (state as { step?: unknown } | null)?.step
  return FLOW_STEPS.find((s) => s === step) ?? null
}

// The owner's setup status, read with the feature flags that decide which steps exist.
function useFlowStatus(user: AuthUser) {
  const flagsLoading = useFlagsmithLoading()?.isLoading ?? false
  const flags = useFlags(['page_inventory'])
  const status = useSetupStatus({
    owner: true,
    vendorsEnabled: flags.page_inventory?.enabled ?? false,
    restaurantId: user.restaurant_id,
  })
  return { status, flagsLoading }
}

// How each panel of the steps list looks; panel 1 (the account) is always done.
function stepStates(
  available: FlowStep[],
  isDone: (step: FlowStep) => boolean,
  skipped: FlowStep[],
): Partial<Record<number, StepState>> {
  const states: Partial<Record<number, StepState>> = { 1: 'done' }
  for (const s of available)
    states[panelNumber(s)] = isDone(s) ? 'done' : skipped.includes(s) ? 'skipped' : 'todo'
  return states
}

// The heading and subtitle above a step, or above the finish screen.
function stepCopy(step: FlowStep | 'finish', somethingLeft: boolean) {
  if (step !== 'finish') return STEP_TEXT[step].question
  return {
    title: somethingLeft ? 'You’re set for now' : 'POWR is ready',
    subtitle: 'Here is where things stand. You can finish the rest any time from Home.',
  }
}

// Skipping the rest of setup. Without a restaurant there is nothing to skip to, so the way out
// is logging out.
function WayOut({
  hasRestaurant,
  onSkip,
  onLoggedOut,
}: {
  hasRestaurant: boolean
  onSkip: () => void
  onLoggedOut: () => void
}) {
  if (hasRestaurant)
    return (
      <button type="button" className="link-button auth-link" onClick={onSkip}>
        Skip setup for now
      </button>
    )
  const logOut = () => {
    void logout()
      .catch(() => undefined)
      .finally(onLoggedOut)
  }
  return (
    <button type="button" className="link-button auth-link" onClick={logOut}>
      Log out
    </button>
  )
}

const ALREADY_DONE: Record<FlowStep, string> = {
  restaurant: 'Your restaurant is added.',
  toast: 'Toast is connected.',
  address: 'Your address is saved. You can change it in Settings.',
  vendors: 'Your vendors are in. Add more on the Vendors page.',
}

type StepBodyProps = {
  step: FlowStep | 'finish'
  isDone: (step: FlowStep) => boolean
  done: (step: FlowStep) => void
  later: (step: FlowStep) => void
  onUserChange: (user: AuthUser) => void
  finishSteps: { id: FlowStep; done: boolean }[]
  onFinish: () => void
}

// The form for the current step, a note when it was done before, or the finish screen.
function StepBody({
  step,
  isDone,
  done,
  later,
  onUserChange,
  finishSteps,
  onFinish,
}: StepBodyProps) {
  if (step === 'finish') return <SetupFinish steps={finishSteps} onFinish={onFinish} />
  if (isDone(step)) return <AlreadyDone onDone={() => done(step)}>{ALREADY_DONE[step]}</AlreadyDone>
  if (step === 'restaurant')
    return (
      <RestaurantStep
        onCreated={(next) => {
          onUserChange(next)
          done('restaurant')
        }}
      />
    )
  if (step === 'toast')
    return <ToastStep onDone={() => done('toast')} onLater={() => later('toast')} />
  if (step === 'address')
    return (
      <AddressForm
        onSaved={() => done('address')}
        onCancel={() => later('address')}
        cancelLabel="Do this later"
      />
    )
  return <VendorStep onDone={() => done('vendors')} onLater={() => later('vendors')} />
}

// "Get POWR ready": after signing up or logging in, a new account adds its restaurant, and an
// owner who hasn't been through it sets up Toast, the delivery address and a first vendor, one
// step at a time, in the same split layout as sign-up. Every step but the restaurant can be done
// later; what is left stays as a reminder on Home (SetupChecklist), whose "Continue setup" opens
// this again, at a given step if it asks for one. Adding the restaurant gives the session that
// restaurant, so the user comes back through onUserChange.
export function SetupFlow({
  user,
  onUserChange,
  onLoggedOut,
}: {
  user: AuthUser
  onUserChange: (user: AuthUser) => void
  onLoggedOut: () => void
}) {
  const navigate = useNavigate()
  const opening = readOpening(useLocation().state)
  const { status, flagsLoading } = useFlowStatus(user)
  const hasRestaurant = user.restaurant_id !== null
  const [current, setCurrent] = useState<FlowStep | 'finish' | null>(null)
  const [doneHere, setDoneHere] = useState<FlowStep[]>([])
  const [skipped, setSkipped] = useState<FlowStep[]>([])

  // Only before the first step: once the restaurant is added, its status is read again while
  // the next step shows.
  const loading =
    current === null &&
    (flagsLoading ||
      [status.toastConnected, status.addressAdded, status.vendorCount].includes(undefined))
  const available = availableSteps(status)
  const isDone = (step: FlowStep) => doneHere.includes(step) || doneBefore(step, status, user)
  const firstOpen =
    opening && available.includes(opening) ? opening : available.find((step) => !isDone(step))
  const step = current ?? firstOpen ?? 'finish'
  // Nothing to set up: straight on to the dashboard.
  const nothingToDo = !loading && current === null && firstOpen === undefined

  // A new step replaces the button that was clicked, so focus moves to its question for keyboard
  // and screen-reader users (not on the first step, where the page has just opened).
  useEffect(() => {
    if (current !== null) document.getElementById('auth-heading')?.focus()
  }, [current])

  const finish = () => {
    markSetupFinished(user.user_id)
    void navigate(APP_PATH, { replace: true })
  }

  useEffect(() => {
    if (!nothingToDo) return
    markSetupFinished(user.user_id)
    void navigate(APP_PATH, { replace: true })
  }, [nothingToDo, navigate, user.user_id])

  if (loading || nothingToDo) return <PowrLoader message="Getting your setup ready…" />

  // The next step still to do after `from`, or the finish screen.
  const nextAfter = (from: FlowStep, justDone: FlowStep[]): FlowStep | 'finish' =>
    available.slice(available.indexOf(from) + 1).find((s) => !justDone.includes(s) && !isDone(s)) ??
    'finish'

  const done = (from: FlowStep) => {
    const nextDone = [...doneHere, from]
    setDoneHere(nextDone)
    setSkipped((list) => list.filter((s) => s !== from))
    setCurrent(nextAfter(from, nextDone))
  }
  const later = (from: FlowStep) => {
    setSkipped((list) => (list.includes(from) ? list : [...list, from]))
    setCurrent(nextAfter(from, doneHere))
  }
  const previous = step === 'finish' ? available.at(-1) : available[available.indexOf(step) - 1]

  const states = stepStates(available, isDone, skipped)
  const hidden = FLOW_STEPS.filter((s) => !available.includes(s)).map(panelNumber)
  const copy = stepCopy(
    step,
    available.some((s) => !isDone(s)),
  )

  return (
    <ToastProvider>
      <AuthLayout
        title={copy.title}
        subtitle={copy.subtitle}
        error={null}
        aside={
          <SetupSteps
            current={step === 'finish' ? FLOW_STEPS.length + 2 : panelNumber(step)}
            states={states}
            hidden={hidden}
          />
        }
        backLink={
          previous && (
            <button type="button" className="btn btn-ghost" onClick={() => setCurrent(previous)}>
              ‹ Back
            </button>
          )
        }
        footer={
          step === 'finish' ? null : (
            <WayOut hasRestaurant={hasRestaurant} onSkip={finish} onLoggedOut={onLoggedOut} />
          )
        }
      >
        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={step}
            className="setup-step-body"
            initial={{ opacity: 0, x: 24 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -24 }}
            transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
          >
            <StepBody
              step={step}
              isDone={isDone}
              done={done}
              later={later}
              onUserChange={onUserChange}
              finishSteps={available.map((s) => ({ id: s, done: isDone(s) }))}
              onFinish={finish}
            />
          </motion.div>
        </AnimatePresence>
      </AuthLayout>
    </ToastProvider>
  )
}
