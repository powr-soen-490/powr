// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useMemo, useState } from 'react'
import {
  ClipboardText,
  CurrencyDollar,
  Egg,
  Target,
  type Icon as PhosphorIcon,
} from '@phosphor-icons/react'
import type { AuthUser } from '../api/auth'
import { FoodPicture } from '../components/FoodPicture'
import { Segmented } from '../components/Segmented'
import type { PageId } from '../layout/navigation'
import { greeting, useFirstName } from '../lib/profile'
import { KpiCard } from './home/KpiCard'
import { IngredientForecast } from './home/IngredientForecast'
import { SavingsHero } from './home/SavingsHero'
import { SyncPill } from './home/SyncPill'
import { TopDishes } from './home/TopDishes'
import { UpcomingDeliveries } from './home/UpcomingDeliveries'
import { useMenuGap } from './home/useMenuGap'
import { SetupChecklist } from './home/SetupChecklist'
import { HomePreview } from './home/HomePreview'
import type { FlowStep } from './setup/SetupFlow'
import { setupSteps, useSetupStatus, type SetupStepId } from './home/useSetupStatus'
import './Home.css'

// Shown until the signed-in restaurant's name is known; the rest of the page is still mock data.
const FALLBACK_RESTAURANT = 'your restaurant'

// Green = to do, red = urgent.
type Tone = 'urgent' | 'todo'

type Task = {
  title: string
  tag: string
  detail: string
  action: string
  target: PageId
  tone: Tone
  icon: PhosphorIcon
}

// Most urgent first.
const TASKS: Task[] = [
  {
    title: '2 orders to approve',
    tag: 'Due tomorrow',
    detail: 'Costco $434 and IGA $312 · approve by Tue, Oct 13 for delivery on time',
    action: 'Review orders',
    target: 'orders',
    tone: 'urgent',
    icon: ClipboardText,
  },
  {
    title: 'Busy Saturday for eggs',
    tag: 'This weekend',
    detail: 'The forecast needs 81 eggs on Saturday, 35% more than a usual Saturday',
    action: 'View forecast',
    target: 'forecast',
    tone: 'todo',
    icon: Egg,
  },
]

const PERIODS: Record<string, string> = {
  Week: 'Last 7 days vs previous 7',
  Month: 'Last 30 days vs previous 30',
  Year: 'Last 12 months vs previous 12',
}

// A picture per ingredient, as in the mockup: its icon from lib/food.ts until a picture is
// uploaded (FoodPicture).
// The tile colour shows the kind of ingredient.
type Category = 'meat' | 'dairy' | 'produce'

// Ordered but not used last month, sorted by the money lost.
type OverOrdered = { ingredient: string; category: Category; kg: number; cost: number }

const OVER_ORDERED = ([
  { ingredient: 'Lamb leg', category: 'meat', kg: 11, cost: 121 },
  { ingredient: 'Feta', category: 'dairy', kg: 8, cost: 96 },
  { ingredient: 'Ground beef', category: 'meat', kg: 5, cost: 40 },
  { ingredient: 'Greek yogurt', category: 'dairy', kg: 4, cost: 24 },
  { ingredient: 'Tomatoes', category: 'produce', kg: 7, cost: 18 },
] satisfies OverOrdered[]).sort((a, b) => b.cost - a.cost)

function NeedsAttention({ tasks, onNavigate }: { tasks: Task[]; onNavigate: (page: PageId) => void }) {
  return (
    <section className="stack" aria-labelledby="home-attention">
      {/* The greeting already counts these tasks, so the heading is for screen readers only. */}
      <h2 id="home-attention" className="visually-hidden">Needs attention, most urgent first</h2>
      <div className="card home-tasks">
        {tasks.map((task, i) => {
          const TaskIcon = task.icon
          return (
            <div key={task.title} className="home-task">
              <div className={`home-task-icon ${task.tone}`}>
                <TaskIcon size={22} weight="duotone" aria-hidden="true" />
              </div>
              <div className="home-task-text">
                <div className="home-task-title">
                  <strong>{task.title}</strong>
                  <span className={`home-tag ${task.tone}`}>{task.tag}</span>
                </div>
                <div className="label">{task.detail}</div>
              </div>
              <button className={`btn ${i === 0 ? 'btn-primary' : 'btn-secondary'}`} onClick={() => onNavigate(task.target)}>
                {task.action}
              </button>
            </div>
          )
        })}
      </div>
    </section>
  )
}

function OverOrderedList({ onOpen }: { onOpen?: () => void }) {
  const maxCost = Math.max(...OVER_ORDERED.map((item) => item.cost))
  return (
    <ul className="home-over-ordered">
      {OVER_ORDERED.map((item) => {
        const content = (
          <>
            <FoodPicture name={item.ingredient} className={`home-over-icon ${item.category}`} />
            <span className="home-over-name">{item.ingredient}</span>
            <span className="home-over-track" aria-hidden="true">
              <span style={{ width: `${(item.cost / maxCost) * 100}%` }} />
            </span>
            <span className="label home-over-kg">{item.kg} kg</span>
            <strong className="home-over-cost">${item.cost}</strong>
          </>
        )
        return (
          <li key={item.ingredient}>
            {onOpen
              ? <button type="button" className="home-over-row" onClick={onOpen} aria-label={`${item.ingredient}: ${item.kg} kg over-ordered, $${item.cost} lost. Open in Vendors`}>{content}</button>
              : <div className="home-over-row">{content}</div>}
          </li>
        )
      })}
    </ul>
  )
}

// The setup flow's step for each reminder that the flow covers (the menu is mapped on its page).
const IN_FLOW: Partial<Record<SetupStepId, FlowStep>> = { name: 'name', toast: 'toast', address: 'address', vendors: 'vendor' }

// The setup reminder's steps and what each step's button opens: the setup flow at that step for
// an owner, the page that does it otherwise. The address and the Toast connection are the
// owner's to set up; each step needs its page to be on.
function useSetup({ user, enabledPages, firstName, onNavigate, onOpenAddress, onContinueSetup }: {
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
  const firstName = useFirstName(user?.user_id)
  const restaurant = user?.restaurant_name || FALLBACK_RESTAURANT
  const visibleTasks = useMemo(() => TASKS.filter((task) => enabledPages.has(task.target)), [enabledPages])
  const setup = useSetup({ user, enabledPages, firstName, onNavigate, onOpenAddress, onContinueSetup })
  const { toastConnected } = setup
  // Until Toast is connected there are no sales behind the numbers, so Home shows them as a
  // blurred example. While that is being checked, only the greeting and the checklist show.
  const preview = toastConnected === false

  return (
    <>
      <header className="home-greeting">
        <div>
          <p className="home-kicker">
            {user?.restaurant_name && <>{user.restaurant_name} · </>}Monday, October 12
          </p>
          <h1>{firstName ? `${greeting()}, ${firstName}` : greeting()}</h1>
          {preview ? (
            <p className="subtitle">Finish setting up and Home fills in with your own numbers.</p>
          ) : toastConnected !== undefined && visibleTasks.length > 0 && (
            <p className="subtitle">
              {visibleTasks.length} {visibleTasks.length === 1 ? 'thing needs' : 'things need'} your attention before the weekend rush.
            </p>
          )}
        </div>
        {/* Until Toast is connected, the checklist's first step says so instead. */}
        {toastConnected !== false && <SyncPill onSync={onOpenSalesImport} />}
      </header>

      {setup.steps && <SetupChecklist steps={setup.steps} onStep={setup.onStep} onContinue={setup.onContinue} />}

      {preview && (
        <HomePreview>
          <HomeNumbers restaurant={restaurant} enabledPages={enabledPages} onNavigate={onNavigate} />
        </HomePreview>
      )}

      {toastConnected !== undefined && !preview && (
        <>
          {visibleTasks.length > 0 && <NeedsAttention tasks={visibleTasks} onNavigate={onNavigate} />}
          <HomeNumbers restaurant={restaurant} enabledPages={enabledPages} onNavigate={onNavigate} />
        </>
      )}
    </>
  )
}

// The forecast, this week's orders, the savings and the lists: Home's numbers.
function HomeNumbers({ restaurant, enabledPages, onNavigate }: {
  restaurant: string
  enabledPages: ReadonlySet<PageId>
  onNavigate: (page: PageId) => void
}) {
  const [period, setPeriod] = useState('Month')
  return (
    <>
      <div className={`home-row ${enabledPages.has('orders') ? 'home-row-main' : ''}`}>
        <IngredientForecast />
        {enabledPages.has('orders') && <UpcomingDeliveries onReview={() => onNavigate('orders')} />}
      </div>

      <div className="home-row home-row-main">
        <SavingsHero restaurant={restaurant} />
        <section className="home-doing" aria-labelledby="home-doing">
          <div className="home-section-head">
            <h2 id="home-doing" className="home-section-title">How POWR is doing</h2>
            <Segmented label="Period" options={Object.keys(PERIODS)} value={period} onChange={setPeriod} />
          </div>
          <span className="label">{PERIODS[period]}</span>
          <KpiCard icon={Target} label="Forecast accuracy" value="91" unit="%" explain="How close the forecast was to what you really used, ingredient by ingredient.">
            <span className="up">↑ 3 pts vs last month</span>
          </KpiCard>
          <KpiCard icon={CurrencyDollar} label="Food cost" value="29" unit="% of sales" explain="What you spent on ingredients, divided by your sales. Most restaurants aim for 28–32%.">
            <div className="home-target" role="img" aria-label="29% is inside the 28 to 32% target">
              <span className="home-target-band" />
              <span className="home-target-mark" />
            </div>
            <span className="label">Target 28–32% · on track</span>
          </KpiCard>
        </section>
      </div>

      <div className="home-row home-row-even">
        <div className="card">
          <div className="home-card-head">
            <div>
              <h2 className="home-card-title">Most over-ordered</h2>
              <p className="label home-card-caption">Last 30 days · bought but not used</p>
            </div>
            <span className="label">Sorted by $ lost</span>
          </div>
          <OverOrderedList onOpen={enabledPages.has('inventory') ? () => onNavigate('inventory') : undefined} />
        </div>
        <TopDishes onOpen={enabledPages.has('menu') ? () => onNavigate('menu') : undefined} />
      </div>
    </>
  )
}
