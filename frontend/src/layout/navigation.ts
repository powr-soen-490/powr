// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

const SETTINGS_FLAG = 'page_settings'

export const PAGE_FLAGS = {
  home: 'page_home',
  orders: 'page_recommended_orders',
  forecast: 'page_forecast',
  menu: 'page_menu_mapping',
  inventory: 'page_inventory',
  settings: SETTINGS_FLAG,
  team: SETTINGS_FLAG, // Shares the existing Settings rollout flag.
  accessRequests: null,
} as const

export type PageId = keyof typeof PAGE_FLAGS
export type PageFlag = Exclude<(typeof PAGE_FLAGS)[PageId], null>

export interface NavigationItem {
  id: PageId
  label: string
  flag: PageFlag | null
}

export const PAGE_FLAG_NAMES: PageFlag[] = [
  ...new Set(Object.values(PAGE_FLAGS).filter((flag): flag is PageFlag => flag !== null)),
]

export const NAV: NavigationItem[] = [
  { id: 'home', label: 'Home', flag: PAGE_FLAGS.home },
  { id: 'orders', label: 'Orders', flag: PAGE_FLAGS.orders },
  { id: 'forecast', label: 'Forecast', flag: PAGE_FLAGS.forecast },
  { id: 'menu', label: 'Menu Mapping', flag: PAGE_FLAGS.menu },
  { id: 'inventory', label: 'Vendors', flag: PAGE_FLAGS.inventory },
  { id: 'team', label: 'Team', flag: PAGE_FLAGS.team },
  { id: 'settings', label: 'Settings', flag: PAGE_FLAGS.settings },
  { id: 'accessRequests', label: 'Access requests', flag: PAGE_FLAGS.accessRequests },
]

export function getVisibleNavigation(
  isEnabled: (flag: PageFlag) => boolean,
): NavigationItem[] {
  return NAV.filter(({ flag }) => flag === null || isEnabled(flag))
}

// Settings shows its main list, or the POS view (Import sales history).
export type SettingsView = 'main' | 'pos' | 'restaurant'

// Router state for a link to "/app" that opens the dashboard on a given page, e.g. the Toast
// connection page's link back to Settings. The dashboard has no URL per page.
export interface DashboardLinkState {
  page: PageId
  settingsView: SettingsView
}

export const SALES_IMPORT_LINK: DashboardLinkState = { page: 'settings', settingsView: 'pos' }
export const SETTINGS_LINK: DashboardLinkState = { page: 'settings', settingsView: 'main' }

// Router state can hold anything (an old tab, another link), so only trust a known page.
export function readDashboardLinkState(state: unknown): DashboardLinkState | null {
  if (typeof state !== 'object' || state === null) return null
  const { page, settingsView } = state as Record<string, unknown>
  const item = NAV.find(({ id }) => id === page)
  if (!item) return null
  return { page: item.id, settingsView: settingsView === 'pos' ? 'pos' : 'main' }
}
