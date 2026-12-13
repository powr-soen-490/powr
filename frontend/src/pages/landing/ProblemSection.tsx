// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useTranslation } from 'react-i18next'
import { SectionIntro } from './SectionIntro'

const STAT_SOURCE = 'https://refed.org/uploads/by-sector-foodservice-1.pdf'

// Why powr exists, with the one sourced industry figure the page shows.
export function ProblemSection() {
  const { t } = useTranslation()
  return (
    <section className="landing-section landing-dark" aria-labelledby="problem-title">
      <div className="landing-container landing-problem">
        <div className="landing-problem-text">
          <SectionIntro
            id="problem-title"
            eyebrow={t('problem.eyebrow')}
            title={t('problem.title')}
            lead={t('problem.body')}
          />
        </div>
        <div className="landing-stat">
          <div className="landing-stat-rule" aria-hidden="true" />
          <p className="landing-stat-number">{t('problem.stat')}</p>
          <p className="landing-stat-text">{t('problem.statText')}</p>
          <p className="landing-stat-source">
            {t('problem.source')} <a href={STAT_SOURCE}>{t('problem.sourceLink')}</a>
          </p>
        </div>
      </div>
    </section>
  )
}
