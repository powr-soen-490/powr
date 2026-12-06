// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useMemo } from 'react'
import type { AuthUser } from '../api/auth'
import type { PageId } from '../layout/navigation'
import { Greeting } from './home/Greeting'
import { HowPowrIsDoing } from './home/HowPowrIsDoing'
import { NeedsAttention } from './home/NeedsAttention'
import { OrderedVsUsedChart } from './home/OrderedVsUsedChart'
import { OverOrdered } from './home/OverOrdered'
import { SavingsHero } from './home/SavingsHero'
import { visibleTasks } from './home/tasks'
import { TopDishes } from './home/TopDishes'
import { UpcomingDeliveries } from './home/UpcomingDeliveries'
import { useMenuGap } from './home/useMenuGap'
import './Home.css'

// Shown until the signed-in restaurant's name is known; the rest of the page is still mock data.
const FALLBACK_RESTAURANT = 'your restaurant'

export function Home({
  user,
  onNavigate,
  enabledPages,
  onOpenSalesImport,
}: {
  user?: AuthUser
  onNavigate: (page: PageId) => void
  enabledPages: ReadonlySet<PageId>
  // Opens Settings > Import sales history; left out when Settings is off.
  onOpenSalesImport?: () => void
}) {
  const menuGap = useMenuGap(enabledPages.has('menu'))
  const tasks = useMemo(() => visibleTasks(menuGap, enabledPages), [menuGap, enabledPages])
  // A link to a page that is turned off is left out.
  const openIf = (page: PageId) => (enabledPages.has(page) ? () => onNavigate(page) : undefined)

  return (
    <>
      <Greeting user={user} taskCount={tasks.length} onAddName={openIf('settings')} onSync={onOpenSalesImport} />

      <SavingsHero restaurant={user?.restaurant_name || FALLBACK_RESTAURANT} />

      {tasks.length > 0 && <NeedsAttention tasks={tasks} onNavigate={onNavigate} />}

      <HowPowrIsDoing />

      <div className="home-charts">
        <div className="card">
          <div className="home-card-head">
            <div>
              <h2 className="home-card-title">Ordered vs actually used</h2>
              <p className="label home-card-caption">Kilograms per week · the gap is food you over-ordered</p>
            </div>
            <div className="home-legend label">
              <span><i className="ordered" />{' '}Ordered</span>
              <span><i className="used" />{' '}Used</span>
            </div>
          </div>
          <OrderedVsUsedChart />
        </div>
        <OverOrdered onOpen={openIf('inventory')} />
      </div>

      <div className="home-bottom">
        <TopDishes onOpen={openIf('menu')} />
        {enabledPages.has('orders') && <UpcomingDeliveries onReview={() => onNavigate('orders')} />}
      </div>
    </>
  )
}
