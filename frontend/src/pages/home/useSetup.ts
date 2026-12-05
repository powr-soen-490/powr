// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import type { AuthUser } from '../../api/auth'
import type { PageId } from '../../layout/navigation'
import type { FlowStep } from '../setup/SetupFlow'
import { useMenuGap } from './useMenuGap'
import { setupSteps, useSetupStatus, type SetupStepId } from './useSetupStatus'

// The setup flow's step for each reminder that the flow covers (the menu is mapped on its page).
const IN_FLOW: Partial<Record<SetupStepId, FlowStep>> = { name: 'name', toast: 'toast', address: 'address', vendors: 'vendor' }

// The setup reminder's steps and what each step's button opens: the setup flow at that step for
// an owner, the page that does it otherwise. The address and the Toast connection are the
// owner's to set up; each step needs its page to be on.
export function useSetup({ user, enabledPages, firstName, onNavigate, onOpenAddress, onContinueSetup }: {
  user?: AuthUser
  enabledPages: ReadonlySet<PageId>
  firstName: string
  onNavigate: (page: PageId) => void
  onOpenAddress?: () => void
  onContinueSetup?: (step?: FlowStep) => void
}) {
  const owner = user?.role === 'owner'
  const status = useSetupStatus({ owner, vendorsEnabled: enabledPages.has('inventory') })
  const menuGap = useMenuGap(enabledPages.has('menu'))
  const named = user && enabledPages.has('settings') ? firstName !== '' : null
  const steps = setupSteps(
    { ...status, addressAdded: onOpenAddress ? status.addressAdded : null },
    menuGap,
    named,
  )
  const flow = owner ? onContinueSetup : undefined
  const onStep = (id: SetupStepId) => {
    const inFlow = IN_FLOW[id]
    if (flow && inFlow) flow(inFlow)
    else if (id === 'address') onOpenAddress?.()
    else if (id === 'menu') onNavigate('menu')
    else if (id === 'vendors') onNavigate('inventory')
    else if (id === 'name') onNavigate('settings')
  }
  // undefined while loading, false until the owner connects Toast, null when it can't be told.
  return { steps, onStep, onContinue: flow && (() => flow()), toastConnected: status.toastConnected }
}
