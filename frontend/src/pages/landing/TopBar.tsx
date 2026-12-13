// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import type { AuthUser } from '../../api/auth'
import wordmark from '../../assets/brand/powr-wordmark-green.png'
import { LanguageToggle } from './LanguageToggle'
import { ProfileMenu } from './ProfileMenu'
import { StableText } from './StableText'

// The sticky bar: logo, section links, language, then Log in and Request access. A signed-in
// visitor already has access, so Profile takes the place of both.
export function TopBar({ user, onLoggedOut }: { user: AuthUser | null; onLoggedOut: () => void }) {
  const { t } = useTranslation()
  return (
    <header className="landing-bar">
      <div className="landing-container landing-bar-inner">
        <div className="landing-bar-left">
          <a href="#top" aria-label={t('nav.home')} className="landing-logo">
            <img src={wordmark} alt="" width={63} height={38} />
          </a>
          <nav aria-label={t('nav.main')} className="landing-bar-nav">
            <a className="landing-nav-link" href="#features">
              {t('nav.features')}
            </a>
            <a className="landing-nav-link" href="#about">
              {t('nav.about')}
            </a>
          </nav>
        </div>
        <div className="landing-bar-right">
          <LanguageToggle />
          {user ? (
            <ProfileMenu user={user} onLoggedOut={onLoggedOut} />
          ) : (
            <>
              <Link className="landing-nav-link" to="/login">
                <StableText i18nKey="nav.login" />
              </Link>
              <a className="btn btn-primary landing-bar-cta" href="#request">
                <StableText i18nKey="nav.requestAccess" />
              </a>
            </>
          )}
        </div>
      </div>
    </header>
  )
}
