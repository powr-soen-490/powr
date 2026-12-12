// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState } from 'react'
import { SignOut } from '@phosphor-icons/react'
import type { AuthUser } from '../api/auth'
import logoGreen from '../assets/brand/powr-wordmark-green.png'
import logoWhite from '../assets/brand/powr-wordmark-white.png'
import { initials } from '../lib/initials'
import { useTheme } from '../lib/theme'
import { restaurantPictureKey, usePicture } from '../lib/pictures'
import type { NavigationItem, PageId } from './navigation'
import { PosStatus } from './PosStatus'
import { LogoutDialog } from './LogoutDialog'
import { NAV_ICONS } from './navIcons'
import { motion } from 'motion/react'

export function Sidebar({
  page,
  items,
  onNavigate,
  user,
  onLoggedOut,
}: {
  page: PageId | null
  items: NavigationItem[]
  onNavigate: (page: PageId) => void
  user?: AuthUser
  onLoggedOut?: () => void
}) {
  // The green logo on the light sidebar, the white one in the dark theme.
  const theme = useTheme()
  const [confirming, setConfirming] = useState(false)
  const visibleItems = items.filter(
    ({ id }) => id !== 'accessRequests' || user?.is_platform_admin === true,
  )
  // The photo uploaded in Settings, or the restaurant's initials until there is one.
  const photo = usePicture(
    user?.restaurant_id ? restaurantPictureKey(user.restaurant_id) : undefined,
  )

  return (
    <nav className="sidebar" aria-label="Main">
      <div className="wordmark">
        <img src={theme === 'dark' ? logoWhite : logoGreen} alt="POWR" />
      </div>

      {user?.restaurant_name && (
        <div className="sidebar-restaurant">
          <span className="sidebar-avatar" aria-hidden="true">
            {photo ? <img src={photo} alt="" /> : initials(user.restaurant_name)}
          </span>
          <strong>{user.restaurant_name}</strong>
        </div>
      )}

      <p className="sidebar-section">{user?.restaurant_id === null ? 'POWR team' : 'Kitchen'}</p>
      {visibleItems.map((item) => {
        const NavIcon = NAV_ICONS[item.id]
        const active = item.id === page
        return (
          <button
            key={item.id}
            className={`nav-item ${active ? 'active' : ''}`}
            aria-current={active ? 'page' : undefined}
            onClick={() => onNavigate(item.id)}
          >
            {active && (
              <motion.span
                layoutId="nav-active"
                className="nav-active-bg"
                aria-hidden="true"
                transition={{ type: 'spring', stiffness: 450, damping: 36 }}
              />
            )}
            <NavIcon size={20} weight={active ? 'duotone' : 'regular'} aria-hidden="true" />
            <span className="nav-label">{item.label}</span>
          </button>
        )
      })}

      <div className="sidebar-footer">
        {user?.restaurant_id && <PosStatus />}

        {user && onLoggedOut && (
          <div className="sidebar-session">
            <span className="sidebar-avatar small" aria-hidden="true">
              {initials(user.email)}
            </span>
            <p>
              Logged in as{' '}
              <span className="sidebar-email" title={user.email}>
                {user.email}
              </span>
            </p>
            <button
              type="button"
              className="sidebar-logout"
              onClick={() => setConfirming(true)}
              aria-label="Log out"
              title="Log out"
            >
              <SignOut size={20} aria-hidden="true" />
            </button>
          </div>
        )}
      </div>

      {onLoggedOut && (
        <LogoutDialog
          open={confirming}
          onClose={() => setConfirming(false)}
          onLoggedOut={onLoggedOut}
        />
      )}
    </nav>
  )
}
