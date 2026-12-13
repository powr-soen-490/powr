// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useLayoutEffect } from 'react'
import { useTranslation } from 'react-i18next'
import type { AuthUser } from '../../api/auth'
import { currentLanguage } from '../../lib/i18n'
import { trackEvent } from '../../lib/usage'
import { TopBar } from './TopBar'
import { Hero } from './Hero'
import { ProblemSection } from './ProblemSection'
import { HowItWorks } from './HowItWorks'
import { Features } from './Features'
import { About } from './About'
import { RequestAccess } from './RequestAccess'
import { Footer } from './Footer'
import './Landing.css'

// The public page at /: what powr does, in one scroll, in English or French (U-S #19, #230).
export function LandingPage({
  user,
  onLoggedOut,
}: {
  user: AuthUser | null
  onLoggedOut: () => void
}) {
  const { i18n } = useTranslation()
  useEffect(() => {
    trackEvent('landing_page_view')
  }, [])

  // Screen readers and the browser's own translation read <html lang>. Only this page is
  // translated so far, so the rest of the app goes back to English when it closes.
  useLayoutEffect(() => {
    document.documentElement.lang = currentLanguage()
    return () => {
      document.documentElement.lang = 'en'
    }
  }, [i18n.resolvedLanguage])

  return (
    <div className="landing">
      <TopBar user={user} onLoggedOut={onLoggedOut} />
      <main>
        <Hero signedIn={user !== null} />
        <ProblemSection />
        <HowItWorks />
        <Features />
        <About />
        <RequestAccess />
      </main>
      <Footer user={user} />
    </div>
  )
}
