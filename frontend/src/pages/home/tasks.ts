// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import {
  ClipboardText,
  Egg,
  type Icon as PhosphorIcon,
} from '@phosphor-icons/react'
import type { PageId } from '../../layout/navigation'

// The Needs attention tasks; still mock data.

// Green = to do, red = urgent.
type Tone = 'urgent' | 'todo'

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

// The tasks to show, leaving out those that lead to a page that is turned off. Setting up
// (mapping the menu among others) is on the setup reminder instead (SetupChecklist).
export function visibleTasks(enabledPages: ReadonlySet<PageId>): Task[] {
  return TASKS.filter((task) => enabledPages.has(task.target))
}
