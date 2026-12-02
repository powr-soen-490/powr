// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useMemo, useState } from 'react'
import {
  ClipboardText,
  CurrencyDollar,
  Egg,
  LinkSimple,
  Target,
  Truck,
  type Icon as PhosphorIcon,
} from '@phosphor-icons/react'
import type { AuthUser } from '../api/auth'
import { FoodPicture } from '../components/FoodPicture'
import { Segmented } from '../components/Segmented'
import type { PageId } from '../layout/navigation'
import { greeting, useFirstName } from '../lib/profile'
import { KpiCard } from './home/KpiCard'
import { OrderedVsUsedChart } from './home/OrderedVsUsedChart'
import { SavingsHero } from './home/SavingsHero'
import { SyncPill } from './home/SyncPill'
import { TopDishes } from './home/TopDishes'
import { UpcomingDeliveries } from './home/UpcomingDeliveries'
import { describeGap, useMenuGap, type MenuGap } from './home/useMenuGap'
import './Home.css'

// Shown until the signed-in restaurant's name is known; the rest of the page is still mock data.
const FALLBACK_RESTAURANT = 'your restaurant'

// Blue = to do, red = urgent, gold = setup (docs/design/brand).
type Tone = 'urgent' | 'todo' | 'setup'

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

// The set-up task, from the real menu: only shown while some dishes are still unmapped.
function menuTask(gap: MenuGap | null): Task | null {
  if (!gap || gap.unmapped === 0) return null
  return {
    title: `${gap.unmapped} menu ${gap.unmapped === 1 ? 'item' : 'items'} not mapped`,
    tag: 'Setup',
    detail: describeGap(gap),
    action: 'Map items',
    target: 'menu',
    tone: 'setup',
    icon: LinkSimple,
  }
}

const PERIODS: Record<string, string> = {
  Week: 'Last 7 days vs previous 7',
  Month: 'Last 30 days vs previous 30',
  Year: 'Last 12 months vs previous 12',
}

// A picture per ingredient, as in the mockup: emoji, which Windows draws as Fluent Emoji (the
// style picked in docs/design/brand), as placeholders until a picture is uploaded (FoodPicture).
// The tile colour shows the kind of ingredient.
type Category = 'meat' | 'dairy' | 'produce'

// Ordered but not used last month, sorted by the money lost.
type OverOrdered = { ingredient: string; emoji: string; category: Category; kg: number; cost: number }

const OVER_ORDERED = ([
  { ingredient: 'Lamb leg', emoji: '🍖', category: 'meat', kg: 11, cost: 121 },
  { ingredient: 'Feta', emoji: '🧀', category: 'dairy', kg: 8, cost: 96 },
  { ingredient: 'Ground beef', emoji: '🥩', category: 'meat', kg: 5, cost: 40 },
  { ingredient: 'Greek yogurt', emoji: '🥣', category: 'dairy', kg: 4, cost: 24 },
  { ingredient: 'Tomatoes', emoji: '🍅', category: 'produce', kg: 7, cost: 18 },
] satisfies OverOrdered[]).sort((a, b) => b.cost - a.cost)

function NeedsAttention({ tasks, onNavigate }: { tasks: Task[]; onNavigate: (page: PageId) => void }) {
  return (
    <section className="stack" aria-labelledby="home-attention">
      <div className="home-section-head">
        <h2 id="home-attention" className="home-section-title">Needs attention</h2>
        <span className="label">Most urgent first</span>
      </div>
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
            <FoodPicture name={item.ingredient} placeholder={item.emoji} className={`home-over-icon ${item.category}`} />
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
  const [period, setPeriod] = useState('Month')
  const firstName = useFirstName(user?.user_id)
  const restaurant = user?.restaurant_name || FALLBACK_RESTAURANT
  const menuGap = useMenuGap(enabledPages.has('menu'))
  const visibleTasks = useMemo(() => {
    const mapping = menuTask(menuGap)
    return [...TASKS, ...(mapping ? [mapping] : [])].filter((task) => enabledPages.has(task.target))
  }, [menuGap, enabledPages])

  return (
    <>
      <header className="home-greeting">
        <div>
          <p className="home-kicker">
            {user?.restaurant_name && <>{user.restaurant_name} · </>}Monday, October 12
          </p>
          <h1>{firstName ? `${greeting()}, ${firstName}` : greeting()}</h1>
          {user && !firstName && enabledPages.has('settings') && (
            <button type="button" className="link home-add-name" onClick={() => onNavigate('settings')}>
              Add your first name
            </button>
          )}
          {visibleTasks.length > 0 && (
            <p className="subtitle">
              {visibleTasks.length} {visibleTasks.length === 1 ? 'thing needs' : 'things need'} your attention before the weekend rush.
            </p>
          )}
        </div>
        <SyncPill onSync={onOpenSalesImport} />
      </header>

      <SavingsHero restaurant={restaurant} />

      {visibleTasks.length > 0 && <NeedsAttention tasks={visibleTasks} onNavigate={onNavigate} />}

      <section className="stack" aria-labelledby="home-doing">
        <div className="home-section-head">
          <h2 id="home-doing" className="home-section-title">How POWR is doing</h2>
          <div className="home-period">
            <span className="label">{PERIODS[period]}</span>
            <Segmented label="Period" options={Object.keys(PERIODS)} value={period} onChange={setPeriod} />
          </div>
        </div>
        <div className="home-kpis">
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
          <KpiCard icon={Truck} label="Orders this week" value="$839" explain="The total of this week's supplier orders, approved or waiting for you.">
            <span className="label">3 suppliers · 1 approved, 2 waiting</span>
          </KpiCard>
        </div>
      </section>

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
      </div>

      <div className="home-bottom">
        <TopDishes onOpen={enabledPages.has('menu') ? () => onNavigate('menu') : undefined} />
        {enabledPages.has('orders') && <UpcomingDeliveries onReview={() => onNavigate('orders')} />}
      </div>
    </>
  )
}
