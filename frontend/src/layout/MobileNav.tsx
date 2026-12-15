// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { AnimatePresence, motion } from 'motion/react'
import { CaretRight, SignOut } from '@phosphor-icons/react'
import type { AuthUser } from '../api/auth'
import logoGreen from '../assets/brand/powr-wordmark-green.png'
import logoWhite from '../assets/brand/powr-wordmark-white.png'
import { initials } from '../lib/initials'
import { useTheme } from '../lib/theme'
import { restaurantPictureKey, usePicture } from '../lib/pictures'
import type { NavigationItem, PageId } from './navigation'
import { NAV_ICONS } from './navIcons'
import { PosStatus } from './PosStatus'
import { LogoutDialog } from './LogoutDialog'

// Shorter names where the tab is narrow.
const TAB_LABELS: Partial<Record<PageId, string>> = { menu: 'Menu' }

type Props = {
  page: PageId | null
  items: NavigationItem[]
  onNavigate: (page: PageId) => void
  user?: AuthUser
  onLoggedOut?: () => void
}

// The restaurant's photo, or its initials when it has none.
function useRestaurantAvatar(user: AuthUser | undefined): ReactNode {
  const photo = usePicture(
    user?.restaurant_id ? restaurantPictureKey(user.restaurant_id) : undefined,
  )
  if (photo) return <img src={photo} alt="" />
  return initials(user?.restaurant_name || user?.email || 'POWR')
}

type MobileBarProps = { avatar: ReactNode | null; active: boolean; onOpen: () => void }

// The logo, and the restaurant button that opens the account sheet once someone is signed in.
function MobileBar({ avatar, active, onOpen }: MobileBarProps) {
  const theme = useTheme()
  return (
    <header className="mobile-bar">
      <img className="mobile-logo" src={theme === 'dark' ? logoWhite : logoGreen} alt="POWR" />
      {avatar !== null && (
        <button
          type="button"
          className={`mobile-account ${active ? 'active' : ''}`}
          onClick={onOpen}
          aria-haspopup="dialog"
          aria-label="Account and settings"
        >
          <span className="sidebar-avatar small" aria-hidden="true">
            {avatar}
          </span>
        </button>
      )}
    </header>
  )
}

type TabBarProps = Pick<Props, 'page' | 'onNavigate'> & { tabs: NavigationItem[] }

// The pages as tabs at the bottom of the screen.
function TabBar({ tabs, page, onNavigate }: TabBarProps) {
  return (
    <nav className="tabbar" aria-label="Main">
      {tabs.map((item) => {
        const TabIcon = NAV_ICONS[item.id]
        const active = item.id === page
        return (
          <button
            key={item.id}
            type="button"
            className={`tab ${active ? 'active' : ''}`}
            aria-current={active ? 'page' : undefined}
            onClick={() => onNavigate(item.id)}
          >
            {active && (
              <motion.span
                layoutId="tab-active"
                className="tab-active-bg"
                aria-hidden="true"
                transition={{ type: 'spring', stiffness: 450, damping: 36 }}
              />
            )}
            <TabIcon size={22} weight={active ? 'fill' : 'regular'} aria-hidden="true" />
            <span>{TAB_LABELS[item.id] ?? item.label}</span>
          </button>
        )
      })}
    </nav>
  )
}

// Who is logged in, with the button that asks to log out.
function SessionRow({ email, onLogOut }: { email: string; onLogOut: () => void }) {
  return (
    <div className="sidebar-session">
      <span className="sidebar-avatar small" aria-hidden="true">
        {initials(email)}
      </span>
      <p>
        Logged in as{' '}
        <span className="sidebar-email" title={email}>
          {email}
        </span>
      </p>
      <button
        type="button"
        className="sidebar-logout"
        onClick={onLogOut}
        aria-label="Log out"
        title="Log out"
      >
        <SignOut size={20} aria-hidden="true" />
      </button>
    </div>
  )
}

// The phone layout (see PHONE_QUERY): the logo and the restaurant at the top, the pages as tabs
// at the bottom within thumb reach. Settings, the Toast status and logging out sit in a sheet
// that the restaurant button opens.
export function MobileNav({ page, items, onNavigate, user, onLoggedOut }: Props) {
  const [sheetOpen, setSheetOpen] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const visibleItems = items.filter(
    ({ id }) => id !== 'accessRequests' || user?.is_platform_admin === true,
  )
  const avatar = useRestaurantAvatar(user)
  const tabs = visibleItems.filter((item) => item.id !== 'settings')
  const settings = visibleItems.find((item) => item.id === 'settings')

  return (
    <>
      <MobileBar
        avatar={user ? avatar : null}
        active={page === 'settings'}
        onOpen={() => setSheetOpen(true)}
      />

      <TabBar tabs={tabs} page={page} onNavigate={onNavigate} />

      <AccountSheet open={sheetOpen} onClose={() => setSheetOpen(false)}>
        {user?.restaurant_name && (
          <div className="sidebar-restaurant">
            <span className="sidebar-avatar" aria-hidden="true">
              {avatar}
            </span>
            <strong>{user.restaurant_name}</strong>
          </div>
        )}
        {settings && (
          <button
            type="button"
            className="sheet-row"
            onClick={() => {
              setSheetOpen(false)
              onNavigate('settings')
            }}
          >
            <NAV_ICONS.settings size={20} aria-hidden="true" />
            <span>{settings.label}</span>
            <CaretRight size={16} aria-hidden="true" />
          </button>
        )}
        {user?.restaurant_id && <PosStatus />}
        {user && onLoggedOut && (
          <SessionRow
            email={user.email}
            onLogOut={() => {
              // Close the sheet first, so Esc in the dialog doesn't close both and lose focus.
              setSheetOpen(false)
              setConfirming(true)
            }}
          />
        )}
      </AccountSheet>

      {onLoggedOut && (
        <LogoutDialog
          open={confirming}
          onClose={() => setConfirming(false)}
          onLoggedOut={() => {
            setSheetOpen(false)
            onLoggedOut()
          }}
        />
      )}
    </>
  )
}

// A sheet that slides up from the bottom. Esc or a tap on the scrim closes it, and focus moves
// in when it opens and back to the button when it closes.
function AccountSheet({
  open,
  onClose,
  children,
}: {
  open: boolean
  onClose: () => void
  children: ReactNode
}) {
  const panel = useRef<HTMLDivElement>(null)
  const closeRef = useRef(onClose)

  useEffect(() => {
    closeRef.current = onClose
  })

  useEffect(() => {
    if (!open) return
    const previous = document.activeElement as HTMLElement | null
    panel.current?.querySelector<HTMLElement>('button')?.focus()
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') closeRef.current()
    }
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('keydown', onKey)
      previous?.focus()
    }
  }, [open])

  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div
          key="sheet-scrim"
          className="sheet-scrim"
          onMouseDown={(e) => e.target === e.currentTarget && onClose()}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.18 }}
        >
          <motion.div
            ref={panel}
            className="sheet"
            role="dialog"
            aria-modal="true"
            aria-label="Account and settings"
            initial={{ y: '100%' }}
            animate={{ y: 0 }}
            exit={{ y: '100%' }}
            transition={{ type: 'spring', stiffness: 420, damping: 40 }}
          >
            <span className="sheet-handle" aria-hidden="true" />
            {children}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body,
  )
}
