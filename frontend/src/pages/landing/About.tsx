// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { GithubLogo } from '@phosphor-icons/react'
import { useTranslation } from 'react-i18next'
import { SectionIntro } from './SectionIntro'
import { TEAM } from './team'

// Who builds POWR and why. John's quote is added here only once he gives his written OK.
export function About() {
  const { t } = useTranslation()
  return (
    <section id="about" className="landing-section" aria-labelledby="about-title">
      <div className="landing-container">
        <SectionIntro id="about-title" eyebrow={t('about.eyebrow')} title={t('about.title')} />
        <div className="landing-about">
          <div className="landing-about-mission">
            <p className="landing-label">{t('about.missionLabel')}</p>
            <p className="landing-mission">{t('about.mission')}</p>
            <p className="landing-about-body">{t('about.body')}</p>
          </div>
          <div className="landing-about-team">
            <p className="landing-label">{t('about.teamLabel')}</p>
            <dl className="landing-team">
              {TEAM.map(({ area, members }) => (
                <div key={area} className="landing-team-row">
                  <dt>{t(`about.roles.${area}`)}</dt>
                  <dd>
                    {members.map(({ handle, lead }) => (
                      <a
                        key={handle}
                        className="landing-handle"
                        href={`https://github.com/${handle}`}
                      >
                        <GithubLogo size={14} aria-hidden="true" />
                        {handle}
                        {lead && (
                          <>
                            {' '}
                            <span className="landing-handle-lead">{t('about.lead')}</span>
                          </>
                        )}
                      </a>
                    ))}
                  </dd>
                </div>
              ))}
            </dl>
          </div>
        </div>
      </div>
    </section>
  )
}
