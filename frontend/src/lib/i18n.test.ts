// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { afterEach, describe, expect, it } from 'vitest'
import i18n, { currentLanguage } from './i18n'

afterEach(async () => {
  await i18n.changeLanguage('en')
  localStorage.clear()
})

describe('i18n', () => {
  it('starts in English in an English browser', () => {
    expect(currentLanguage()).toBe('en')
  })

  it('switches to French and remembers it', async () => {
    await i18n.changeLanguage('fr')

    expect(localStorage.getItem('powr.language')).toBe('fr')
    expect(i18n.t('lang.label', { ns: 'landing' })).toBe('Langue')
  })

  it('falls back to English for an unsupported language', async () => {
    await i18n.changeLanguage('de')

    expect(currentLanguage()).toBe('en')
  })
})
