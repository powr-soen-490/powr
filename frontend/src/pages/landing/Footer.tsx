// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import type { AuthUser } from '../../api/auth'
import wordmark from '../../assets/brand/powr-wordmark-white.png'
import { APP_PATH } from '../../lib/routes'

const CONTACT_EMAIL = 'powrcapstone@gmail.com'
const REPOSITORY = 'https://github.com/powr-soen-490/powr'
// The EULA, which also holds the privacy terms (sections 4 to 9), on the project wiki. The page
// name has a Unicode hyphen (U+2010) in "end‐user".
const EULA_URL =
  'https://github.com/powr-soen-490/powr/wiki/User-consent-and-end%E2%80%90user-license-agreement'

export function Footer({ user }: { user: AuthUser | null }) {
  const { t } = useTranslation()
  return (
    <footer className="landing-footer">
      <div className="landing-container">
        <div className="landing-footer-top">
          <div className="landing-footer-brand">
            <img src={wordmark} alt="POWR" width={73} height={44} />
            <p>{t('footer.tagline')}</p>
          </div>
          <nav aria-label={t('footer.label')} className="landing-footer-nav">
            <div className="landing-footer-column">
              <p className="landing-footer-heading">{t('footer.product')}</p>
              <a href="#features">{t('nav.features')}</a>
              <a href="#how">{t('footer.howItWorks')}</a>
              <a href="#request">{t('nav.requestAccess')}</a>
              {user ? (
                <Link to={APP_PATH}>{t('nav.dashboard')}</Link>
              ) : (
                <Link to="/login">{t('nav.login')}</Link>
              )}
            </div>
            <div className="landing-footer-column">
              <p className="landing-footer-heading">{t('footer.project')}</p>
              <a href="#about">{t('footer.aboutUs')}</a>
              <a href={REPOSITORY}>{t('footer.github')}</a>
            </div>
            <div className="landing-footer-column">
              <p className="landing-footer-heading">{t('footer.legal')}</p>
              <a href={EULA_URL}>{t('footer.eula')}</a>
              <a href={EULA_URL}>{t('footer.privacy')}</a>
            </div>
            <div className="landing-footer-column">
              <p className="landing-footer-heading">{t('footer.contact')}</p>
              <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>
            </div>
          </nav>
        </div>
        <div className="landing-footer-bottom">
          <span>{t('footer.copyright', { year: new Date().getFullYear() })}</span>
          <span>{t('footer.noTrackers')}</span>
        </div>
      </div>
    </footer>
  )
}
