// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import {
  ClipboardText,
  Egg,
  LinkSimple,
  type Icon as PhosphorIcon,
} from '@phosphor-icons/react'
import type { PageId } from '../../layout/navigation'
import { describeGap, type MenuGap } from './useMenuGap'

// The Needs attention tasks; still mock data apart from the menu mapping one.

// Blue = to do, red = urgent, gold = setup (docs/design/brand).
type Tone = 'urgent' | 'todo' | 'setup'

export type Task = {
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

// The tasks to show, leaving out those that lead to a page that is turned off.
export function visibleTasks(gap: MenuGap | null, enabledPages: ReadonlySet<PageId>): Task[] {
  const mapping = menuTask(gap)
  return [...TASKS, ...(mapping ? [mapping] : [])].filter((task) => enabledPages.has(task.target))
}
