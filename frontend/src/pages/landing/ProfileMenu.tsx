// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useId, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { CaretDown, SignOut, SquaresFour } from '@phosphor-icons/react'
import { Link } from 'react-router'
import type { AuthUser } from '../../api/auth'
import { LogoutDialog } from '../../layout/LogoutDialog'
import { initials } from '../../lib/initials'
import { APP_PATH } from '../../lib/routes'
import { StableText } from './StableText'

// What a signed-in visitor sees in place of "Log in": Profile opens a menu that says who is
// signed in, with Dashboard and Log out.
export function ProfileMenu({ user, onLoggedOut }: { user: AuthUser; onLoggedOut: () => void }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const menuId = useId()
  const wrapper = useRef<HTMLDivElement>(null)
  const button = useRef<HTMLButtonElement>(null)

  // A click anywhere else closes the menu; Esc closes it and returns to the Profile button.
  useEffect(() => {
    if (!open) return
    const closeOutside = (event: PointerEvent) => {
      if (!wrapper.current?.contains(event.target as Node)) setOpen(false)
    }
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return
      setOpen(false)
      button.current?.focus()
    }
    document.addEventListener('pointerdown', closeOutside)
    document.addEventListener('keydown', closeOnEscape)
    return () => {
      document.removeEventListener('pointerdown', closeOutside)
      document.removeEventListener('keydown', closeOnEscape)
    }
  }, [open])

  return (
    <div className="landing-profile" ref={wrapper}>
      <button
        ref={button}
        type="button"
        className="landing-profile-button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => setOpen((isOpen) => !isOpen)}
      >
        <span className="landing-avatar" aria-hidden="true">
          {initials(user.email)}
        </span>
        <StableText i18nKey="nav.profile" />
        <CaretDown size={14} aria-hidden="true" />
      </button>
      {open && (
        <div id={menuId} role="menu" aria-label={t('nav.profile')} className="landing-profile-menu">
          <div role="none" className="landing-profile-who">
            <span>{t('nav.account')}</span>
            <strong title={user.email}>{user.email}</strong>
          </div>
          <Link role="menuitem" to={APP_PATH} className="landing-profile-item">
            <SquaresFour size={16} aria-hidden="true" />
            {t('nav.dashboard')}
          </Link>
          <button
            type="button"
            role="menuitem"
            className="landing-profile-item"
            onClick={() => {
              setOpen(false)
              setConfirming(true)
            }}
          >
            <SignOut size={16} aria-hidden="true" />
            {t('nav.logout')}
          </button>
        </div>
      )}
      <LogoutDialog
        open={confirming}
        onClose={() => setConfirming(false)}
        onLoggedOut={onLoggedOut}
      />
    </div>
  )
}
