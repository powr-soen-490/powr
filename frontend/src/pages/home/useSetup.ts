// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import type { AuthUser } from '../../api/auth'
import type { PageId } from '../../layout/navigation'
import { isFlowStep, type FlowStep, type SetupStepId } from '../../lib/setupSteps'
import { useMenuGap } from './useMenuGap'
import { setupSteps, useSetupStatus } from './useSetupStatus'

// The setup reminder's steps and what each step's button opens: the setup flow at that step for
// an owner, the page that does it otherwise. The address and the Toast connection are the
// owner's to set up; each step needs its page to be on.
export function useSetup({
  user,
  enabledPages,
  firstName,
  onNavigate,
  onOpenAddress,
  onContinueSetup,
}: {
  user?: AuthUser
  enabledPages: ReadonlySet<PageId>
  firstName: string
  onNavigate: (page: PageId) => void
  onOpenAddress?: () => void
  onContinueSetup?: (step?: FlowStep) => void
}) {
  const owner = user?.role === 'owner'
  const status = useSetupStatus({
    owner,
    vendorsEnabled: enabledPages.has('inventory'),
    restaurantId: user?.restaurant_id,
  })
  const menuGap = useMenuGap(enabledPages.has('menu'))
  const named = user && enabledPages.has('settings') ? firstName !== '' : null
  const steps = setupSteps(
    {
      ...status,
      // Connecting Toast is the owner's to do, so it isn't a step for anyone else.
      toastConnected: owner ? status.toastConnected : null,
      addressAdded: onOpenAddress ? status.addressAdded : null,
    },
    menuGap,
    named,
  )
  const flow = owner ? onContinueSetup : undefined
  const onStep = (id: SetupStepId) => {
    if (flow && isFlowStep(id)) flow(id)
    else if (id === 'address') onOpenAddress?.()
    else if (id === 'menu') onNavigate('menu')
    else if (id === 'vendors') onNavigate('inventory')
    else if (id === 'name') onNavigate('settings')
  }
  // "Continue setup" only while a step the flow covers is left (the menu is mapped on its page).
  const flowLeft = steps?.some((step) => !step.done && isFlowStep(step.id)) ?? false
  // undefined while loading, false until Toast is connected, null when it can't be told.
  return {
    steps,
    onStep,
    onContinue: flow && flowLeft ? () => flow() : undefined,
    toastConnected: status.toastConnected,
    owner,
  }
}
