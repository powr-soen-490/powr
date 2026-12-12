// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useMemo } from 'react'
import type { AuthUser } from '../api/auth'
import type { PageId } from '../layout/navigation'
import { useFirstName } from '../lib/profile'
import { Greeting } from './home/Greeting'
import { HomePreview } from './home/HomePreview'
import { HowPowrIsDoing } from './home/HowPowrIsDoing'
import { IngredientForecast } from './home/IngredientForecast'
import { NeedsAttention } from './home/NeedsAttention'
import { OverOrdered } from './home/OverOrdered'
import { SavingsHero } from './home/SavingsHero'
import { SetupChecklist } from './home/SetupChecklist'
import { visibleTasks } from './home/tasks'
import { TopDishes } from './home/TopDishes'
import { UpcomingDeliveries } from './home/UpcomingDeliveries'
import { useSetup } from './home/useSetup'
import type { FlowStep } from '../lib/setupSteps'
import './Home.css'
import './Home.panels.css'

// Shown until the signed-in restaurant's name is known; the rest of the page is still mock data.
const FALLBACK_RESTAURANT = 'your restaurant'

export function Home({
  user,
  onNavigate,
  enabledPages,
  onOpenSalesImport,
  onOpenAddress,
  onContinueSetup,
}: {
  user?: AuthUser
  onNavigate: (page: PageId) => void
  enabledPages: ReadonlySet<PageId>
  // Opens Settings > Import sales history; left out when Settings is off.
  onOpenSalesImport?: () => void
  // Opens Settings with the delivery address form; left out when Settings is off.
  onOpenAddress?: () => void
  // Opens the setup flow, at a given step or the first one left.
  onContinueSetup?: (step?: FlowStep) => void
}) {
  const firstName = useFirstName(user?.user_id) || user?.first_name || ''
  const restaurant = user?.restaurant_name || FALLBACK_RESTAURANT
  const tasks = useMemo(() => visibleTasks(enabledPages), [enabledPages])
  const setup = useSetup({
    user,
    enabledPages,
    firstName,
    onNavigate,
    onOpenAddress,
    onContinueSetup,
  })
  // Until Toast is connected there are no sales behind the numbers, so Home shows them as a
  // blurred example; also when it can't be told (offline), so they are never taken as real.
  // While that is being checked, only the greeting and the checklist show.
  const toastConnected =
    setup.toastConnected === undefined ? undefined : setup.toastConnected === true
  const preview = toastConnected === false

  return (
    <>
      <Greeting
        user={user}
        taskCount={tasks.length}
        toastConnected={toastConnected}
        onSync={onOpenSalesImport}
      />

      {setup.steps && (
        <SetupChecklist steps={setup.steps} onStep={setup.onStep} onContinue={setup.onContinue} />
      )}

      {preview && (
        <HomePreview canConnect={setup.owner}>
          <HomeNumbers
            restaurant={restaurant}
            enabledPages={enabledPages}
            onNavigate={onNavigate}
          />
        </HomePreview>
      )}

      {toastConnected !== undefined && !preview && (
        <>
          {tasks.length > 0 && <NeedsAttention tasks={tasks} onNavigate={onNavigate} />}
          <HomeNumbers
            restaurant={restaurant}
            enabledPages={enabledPages}
            onNavigate={onNavigate}
          />
        </>
      )}
    </>
  )
}

// The forecast, this week's orders, the savings and the lists: Home's numbers.
function HomeNumbers({
  restaurant,
  enabledPages,
  onNavigate,
}: {
  restaurant: string
  enabledPages: ReadonlySet<PageId>
  onNavigate: (page: PageId) => void
}) {
  // A link to a page that is turned off is left out.
  const openIf = (page: PageId) => (enabledPages.has(page) ? () => onNavigate(page) : undefined)
  return (
    <>
      <div className={`home-row ${enabledPages.has('orders') ? 'home-row-main' : ''}`}>
        <IngredientForecast />
        {enabledPages.has('orders') && <UpcomingDeliveries onReview={() => onNavigate('orders')} />}
      </div>

      <div className="home-row home-row-main">
        <SavingsHero restaurant={restaurant} />
        <HowPowrIsDoing />
      </div>

      <div className="home-row home-row-even">
        <OverOrdered onOpen={openIf('inventory')} />
        <TopDishes onOpen={openIf('menu')} />
      </div>
    </>
  )
}
