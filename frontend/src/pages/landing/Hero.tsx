// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { ArrowRight, Check } from '@phosphor-icons/react'
import { Trans, useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import heroDashboard from '../../assets/landing/hero-dashboard.jpg'
import { APP_PATH } from '../../lib/routes'

// The first screen: what powr does, the two ways forward and the real dashboard. A signed-in
// visitor already has an account, so the main button takes them to their dashboard instead.
export function Hero({ signedIn }: { signedIn: boolean }) {
  const { t } = useTranslation()
  const checks = t('hero.checks', { returnObjects: true }) as string[]
  return (
    <section id="top" className="landing-hero" aria-labelledby="hero-title">
      <div className="landing-container landing-hero-intro">
        <p className="landing-eyebrow">{t('hero.eyebrow')}</p>
        <h1 id="hero-title" className="landing-h1">
          <Trans i18nKey="hero.title" components={{ 1: <span className="landing-h1-accent" /> }} />
        </h1>
        <p className="landing-hero-lead">{t('hero.lead')}</p>
        <div className="landing-hero-actions">
          {signedIn ? (
            <Link className="btn btn-primary landing-btn-large" to={APP_PATH}>
              {t('hero.ctaSignedIn')}
              <ArrowRight size={16} aria-hidden="true" />
            </Link>
          ) : (
            <a className="btn btn-primary landing-btn-large" href="#request">
              {t('hero.cta')}
              <ArrowRight size={16} aria-hidden="true" />
            </a>
          )}
          <a className="btn btn-secondary landing-btn-large" href="#how">
            {t('hero.secondary')}
          </a>
        </div>
        <ul className="landing-checks">
          {checks.map((check) => (
            <li key={check}>
              <Check size={16} weight="bold" aria-hidden="true" />
              {check}
            </li>
          ))}
        </ul>
      </div>
      <figure className="landing-container landing-shot">
        <div className="landing-shot-frame">
          <img src={heroDashboard} alt={t('hero.imageAlt')} width={1176} height={605} />
        </div>
        <div className="landing-shot-fade" aria-hidden="true" />
        <figcaption>{t('hero.caption')}</figcaption>
      </figure>
    </section>
  )
}
