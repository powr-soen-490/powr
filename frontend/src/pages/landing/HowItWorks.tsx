// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { SectionIntro } from './SectionIntro'

interface Step {
  title: string
  body: string
}

// Three steps, each with a small picture of that part of the app (decorative: the text says it all).
export function HowItWorks() {
  const { t } = useTranslation()
  const steps = t('how.steps', { returnObjects: true }) as Step[]
  const chips = t('how.recipe.chips', { returnObjects: true }) as string[]
  // Every picture is the same two-column grid (details left, action right), so the cards keep
  // the same shape in English and French.
  const pictures: ReactNode[] = [
    <>
      <span className="landing-stack">
        <span className="landing-inline">
          <span className="landing-sync-dot" />
          <strong>{t('how.sync.pos')}</strong>
        </span>
        <span className="landing-muted">{t('how.sync.status')}</span>
      </span>
      <span className="landing-step-action">{t('how.sync.action')}</span>
    </>,
    <span className="landing-stack">
      <strong>{t('how.recipe.dish')}</strong>
      <span className="landing-chips">
        {chips.map((chip) => (
          <span key={chip} className="landing-chip">
            {chip}
          </span>
        ))}
      </span>
    </span>,
    <>
      <span className="landing-stack">
        <strong>{t('how.order.supplier')}</strong>
        <span className="landing-muted">{t('how.order.detail')}</span>
      </span>
      <span className="landing-fake-button">{t('how.order.action')}</span>
    </>,
  ]
  return (
    <section id="how" className="landing-section" aria-labelledby="how-title">
      <div className="landing-container">
        <SectionIntro
          id="how-title"
          eyebrow={t('how.eyebrow')}
          title={t('how.title')}
          lead={t('how.lead')}
        />
        <ol className="landing-steps">
          {steps.map((step, index) => (
            <li key={step.title} className="landing-step">
              <span className="landing-step-number">{`0${index + 1} / 03`}</span>
              <h3 className="landing-h3">{step.title}</h3>
              <p className="landing-step-body">{step.body}</p>
              <div className="landing-step-picture" aria-hidden="true">
                {pictures[index]}
              </div>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}
