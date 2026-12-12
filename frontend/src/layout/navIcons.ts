// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import {
  ChartLineUp,
  ClipboardText,
  ForkKnife,
  Gear,
  House,
  ShieldCheck,
  Truck,
  UsersThree,
  type Icon as PhosphorIcon,
} from '@phosphor-icons/react'
import type { PageId } from './navigation'

// The icon for each page, in the sidebar and in the phone layout's tabs.
export const NAV_ICONS: Record<PageId, PhosphorIcon> = {
  home: House,
  orders: ClipboardText,
  forecast: ChartLineUp,
  menu: ForkKnife,
  inventory: Truck,
  team: UsersThree,
  settings: Gear,
  accessRequests: ShieldCheck,
}
