// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { AnimatePresence, motion } from 'motion/react'
import { useFlags, useFlagsmithLoading } from '@flagsmith/flagsmith/react'
import type { AuthUser } from '../../api/auth'
import AuthLayout from '../../components/auth/AuthLayout'
import { SetupSteps, type StepState } from '../../components/auth/SetupSteps'
import { PowrLoader } from '../../components/PowrLoader'
import { ToastProvider } from '../../components/Toast'
import { useFirstName } from '../../lib/profile'
import { markSetupFinished } from '../../lib/setupProgress'
import { useSetupStatus, type SetupStatus } from '../home/useSetupStatus'
import { AddressForm } from '../settings/AddressForm'
import { AlreadyDone, NameStep, ToastStep, VendorStep } from './SetupForms'
import { SetupFinish } from './SetupFinish'
import './SetupFlow.css'

export type FlowStep = 'name' | 'toast' | 'address' | 'vendor'

const ORDER: FlowStep[] = ['name', 'toast', 'address', 'vendor']
// Each step's place in the steps panel, after "Create your account".
const PANEL_NUMBER: Record<FlowStep, number> = { name: 2, toast: 3, address: 4, vendor: 5 }

const COPY: Record<FlowStep, { title: string; subtitle: string }> = {
  name: { title: 'What should we call you?', subtitle: 'POWR greets you by name on your dashboard.' },
  toast: {
    title: 'Connect Toast',
    subtitle: 'Paste your Toast API keys. POWR finds your restaurant and imports your sales, so the forecast uses your own numbers.',
  },
  address: {
    title: 'Where do deliveries go?',
    subtitle: "Your restaurant's address. The vendor marketplace shows the vendors that deliver there.",
  },
  vendor: {
    title: 'Add a vendor',
    subtitle: 'Someone you buy ingredients from. You can add their items and prices later on the Vendors page.',
  },
}

// Steps the owner can do here: a step is left out when its status can't be read.
function availableSteps(status: SetupStatus): FlowStep[] {
  return ORDER.filter((step) => {
    if (step === 'toast') return status.toastConnected !== null
    if (step === 'address') return status.addressAdded !== null
    if (step === 'vendor') return status.vendorCount !== null
    return true
  })
}

function doneBefore(step: FlowStep, status: SetupStatus, firstName: string): boolean {
  if (step === 'name') return firstName !== ''
  if (step === 'toast') return status.toastConnected === true
  if (step === 'address') return status.addressAdded === true
  return (status.vendorCount ?? 0) > 0
}

function readOpening(state: unknown): FlowStep | null {
  const step = (state as { step?: unknown } | null)?.step
  return ORDER.find((s) => s === step) ?? null
}

// "Get POWR ready": after signing up or logging in, an owner who hasn't been through it sets up
// their name, Toast, the delivery address and a first vendor, one step at a time, in the same
// split layout as sign-up. Every step can be done later; what is left stays as a reminder on Home
// (SetupChecklist), whose "Continue setup" opens this again, at a given step if it asks for one.
export function SetupFlow({ user }: { user: AuthUser }) {
  const navigate = useNavigate()
  const opening = readOpening(useLocation().state)
  const flagsLoading = useFlagsmithLoading()?.isLoading ?? false
  const flags = useFlags(['page_inventory'])
  const status = useSetupStatus({ owner: true, vendorsEnabled: flags.page_inventory?.enabled ?? false })
  const firstName = useFirstName(user.user_id)
  const [current, setCurrent] = useState<FlowStep | 'finish' | null>(null)
  const [doneHere, setDoneHere] = useState<FlowStep[]>([])
  const [skipped, setSkipped] = useState<FlowStep[]>([])

  const loading = flagsLoading || [status.toastConnected, status.addressAdded, status.vendorCount].includes(undefined)
  const available = availableSteps(status)
  const isDone = (step: FlowStep) => doneHere.includes(step) || doneBefore(step, status, firstName)
  const firstOpen = opening && available.includes(opening) ? opening : available.find((step) => !isDone(step))
  const step = current ?? firstOpen ?? 'finish'
  // Nothing to set up: straight on to the dashboard.
  const nothingToDo = !loading && current === null && firstOpen === undefined

  const finish = () => {
    markSetupFinished(user.user_id)
    void navigate('/', { replace: true })
  }

  useEffect(() => {
    if (!nothingToDo) return
    markSetupFinished(user.user_id)
    void navigate('/', { replace: true })
  }, [nothingToDo, navigate, user.user_id])

  if (loading || nothingToDo) return <PowrLoader message="Getting your setup ready…" />

  // The next step still to do after `from`, or the finish screen.
  const nextAfter = (from: FlowStep, justDone: FlowStep[]): FlowStep | 'finish' =>
    available.slice(available.indexOf(from) + 1).find((s) => !justDone.includes(s) && !isDone(s)) ?? 'finish'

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

  const states: Partial<Record<number, StepState>> = { 1: 'done' }
  for (const s of available) states[PANEL_NUMBER[s]] = isDone(s) ? 'done' : skipped.includes(s) ? 'skipped' : 'todo'
  const hidden = ORDER.filter((s) => !available.includes(s)).map((s) => PANEL_NUMBER[s])

  const copy = step === 'finish'
    ? { title: skipped.length > 0 ? 'You’re set for now' : 'POWR is ready', subtitle: 'Here is where things stand. You can finish the rest any time from Home.' }
    : COPY[step]

  return (
    <ToastProvider>
      <AuthLayout
        title={copy.title}
        subtitle={copy.subtitle}
        error={null}
        aside={<SetupSteps current={step === 'finish' ? 6 : PANEL_NUMBER[step]} states={states} hidden={hidden} />}
        backLink={previous && (
          <button type="button" className="btn btn-ghost" onClick={() => setCurrent(previous)}>‹ Back</button>
        )}
        footer={step === 'finish' ? null : (
          <button type="button" className="link-button auth-link" onClick={finish}>Skip setup for now</button>
        )}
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
            {step === 'name' && (
              <NameStep userId={user.user_id} initial={firstName} onDone={() => done('name')} onLater={() => later('name')} />
            )}
            {step === 'toast' && (isDone('toast')
              ? <AlreadyDone onDone={() => done('toast')}>Toast is connected.</AlreadyDone>
              : <ToastStep onDone={() => done('toast')} onLater={() => later('toast')} />)}
            {step === 'address' && (isDone('address')
              ? <AlreadyDone onDone={() => done('address')}>Your address is saved. You can change it in Settings.</AlreadyDone>
              : <AddressForm onSaved={() => done('address')} onCancel={() => later('address')} cancelLabel="Do this later" />)}
            {step === 'vendor' && (isDone('vendor')
              ? <AlreadyDone onDone={() => done('vendor')}>Your vendors are in. Add more on the Vendors page.</AlreadyDone>
              : <VendorStep onDone={() => done('vendor')} onLater={() => later('vendor')} />)}
            {step === 'finish' && (
              <SetupFinish
                steps={available.map((s) => ({ id: s, done: isDone(s) }))}
                onFinish={finish}
              />
            )}
          </motion.div>
        </AnimatePresence>
      </AuthLayout>
    </ToastProvider>
  )
}
