// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import forecastShot from '../../assets/landing/feature-forecast.jpg'
import ordersShot from '../../assets/landing/feature-orders.jpg'
import vendorsShot from '../../assets/landing/feature-vendors.jpg'
import { SectionIntro } from './SectionIntro'

// Menu mapping is empty until Toast sales are imported, and the only Toast data in development is
// a scrubbed week of a real restaurant, so this card is a drawing of the recipe editor rather than
// a screenshot. It shows only what the editor does today: ingredients and modifiers. Like the
// screenshots beside it, it stays in English whatever the page's language.
const RECIPE_ROWS: [string, string][] = [
  ['Chicken thigh', '180 g'],
  ['Pita bread', '1 each'],
  ['Tzatziki', '60 g'],
  ['Tomato', '40 g'],
]

function RecipePicture() {
  return (
    <div className="landing-card-drawing">
      <div className="landing-card-meta">
        <strong>Chicken souvlaki plate</strong>
        <span>Toast item · $18.50</span>
      </div>
      <div className="landing-mini-table">
        {RECIPE_ROWS.map(([ingredient, amount]) => (
          <div key={ingredient} className="landing-mini-row">
            <span>{ingredient}</span>
            <span className="landing-muted">{amount}</span>
          </div>
        ))}
      </div>
      <div className="landing-inline">
        <span className="landing-chip">Modifier: extra feta</span>
        <span className="landing-muted">adds Feta 30 g</span>
      </div>
    </div>
  )
}

// Screenshots of the real pages, with a sample restaurant and sample data. The card text says
// what each shows, so the pictures are decorative.
function Screenshot({ src, whole = false }: { src: string; whole?: boolean }) {
  const className = whole ? 'landing-card-shot landing-card-shot-whole' : 'landing-card-shot'
  return <img className={className} src={src} alt="" loading="lazy" />
}

const CARDS: { key: 'forecast' | 'recipes' | 'orders' | 'vendors'; picture: ReactNode }[] = [
  { key: 'forecast', picture: <Screenshot src={forecastShot} whole /> },
  { key: 'recipes', picture: <RecipePicture /> },
  { key: 'orders', picture: <Screenshot src={ordersShot} /> },
  { key: 'vendors', picture: <Screenshot src={vendorsShot} /> },
]

// The four features live by Release 2, each with a picture of it.
export function Features() {
  const { t } = useTranslation()
  return (
    <section
      id="features"
      className="landing-section landing-section-cream"
      aria-labelledby="features-title"
    >
      <div className="landing-container">
        <SectionIntro
          id="features-title"
          eyebrow={t('features.eyebrow')}
          title={t('features.title')}
          lead={t('features.lead')}
        />
        <div className="landing-cards">
          {CARDS.map(({ key, picture }) => (
            <article key={key} className="landing-card">
              <div className="landing-card-picture" aria-hidden="true">
                {picture}
              </div>
              <div className="landing-card-text">
                <h3 className="landing-h3">{t(`features.${key}.title`)}</h3>
                <p>{t(`features.${key}.body`)}</p>
              </div>
            </article>
          ))}
        </div>
      </div>
    </section>
  )
}
