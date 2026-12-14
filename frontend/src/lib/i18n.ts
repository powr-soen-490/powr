// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import i18n from 'i18next'
import LanguageDetector from 'i18next-browser-languagedetector'
import { initReactI18next } from 'react-i18next'
import enLanding from '../locales/en/landing.json'
import frLanding from '../locales/fr/landing.json'

// Translations for the whole app. Only the landing page is translated so far: other pages add
// their own namespace (one JSON file per language in src/locales/<language>/) when they move over.
export const SUPPORTED_LANGUAGES = ['en', 'fr'] as const
export type Language = (typeof SUPPORTED_LANGUAGES)[number]

// Where the visitor's choice is kept. A first visit follows the browser's language.
export const LANGUAGE_STORAGE_KEY = 'powr.language'

void i18n
  .use(LanguageDetector)
  .use(initReactI18next)
  .init({
    resources: {
      en: { landing: enLanding },
      fr: { landing: frLanding },
    },
    ns: ['landing'],
    defaultNS: 'landing',
    fallbackLng: 'en',
    supportedLngs: SUPPORTED_LANGUAGES,
    nonExplicitSupportedLngs: true,
    load: 'languageOnly',
    initAsync: false,
    interpolation: { escapeValue: false },
    detection: {
      order: ['localStorage', 'navigator'],
      lookupLocalStorage: LANGUAGE_STORAGE_KEY,
      caches: ['localStorage'],
    },
  })

// The language the page is shown in, reduced to one we support ("fr-CA" is French).
export function currentLanguage(): Language {
  const resolved = i18n.resolvedLanguage ?? 'en'
  return resolved.startsWith('fr') ? 'fr' : 'en'
}

export default i18n
