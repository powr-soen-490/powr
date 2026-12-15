// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useTranslation } from 'react-i18next'
import { currentLanguage, SUPPORTED_LANGUAGES } from '../../lib/i18n'

// A label as wide as its longest translation: every translation sits in the same grid cell and
// only the current one shows. The top bar keeps its width when the language changes, so the
// EN/FR switch doesn't shift under the pointer while its highlight slides.
export function StableText({ i18nKey }: { i18nKey: string }) {
  const { i18n } = useTranslation()
  const active = currentLanguage()
  return (
    <span className="landing-stable">
      {SUPPORTED_LANGUAGES.map((language) => (
        <span
          key={language}
          className={language === active ? undefined : 'landing-stable-hidden'}
          aria-hidden={language === active ? undefined : true}
        >
          {i18n.getFixedT(language)(i18nKey)}
        </span>
      ))}
    </span>
  )
}
