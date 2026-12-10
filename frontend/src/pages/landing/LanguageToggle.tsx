// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useId } from 'react'
import { motion } from 'motion/react'
import { useTranslation } from 'react-i18next'
import { currentLanguage, SUPPORTED_LANGUAGES } from '../../lib/i18n'

// EN | FR switch. i18n remembers the choice for the next visit. Like the app's Segmented
// selector, the highlight slides from the old language to the new one.
export function LanguageToggle() {
  const { t, i18n } = useTranslation()
  const active = currentLanguage()
  const pill = useId()
  return (
    <div role="group" aria-label={t('lang.label')} className="landing-lang">
      {SUPPORTED_LANGUAGES.map((language) => (
        <button
          key={language}
          type="button"
          lang={language}
          title={t(`lang.${language}Name`)}
          aria-pressed={active === language}
          onClick={() => void i18n.changeLanguage(language)}
        >
          {active === language && (
            <motion.span
              layoutId={pill}
              className="landing-lang-pill"
              aria-hidden="true"
              transition={{ type: 'spring', stiffness: 500, damping: 38 }}
            />
          )}
          <span className="landing-lang-label">{t(`lang.${language}`)}</span>
        </button>
      ))}
    </div>
  )
}
