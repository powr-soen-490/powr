// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import { MotionConfig } from 'motion/react'
import App from './App.tsx'
import { FeatureFlagsProvider } from './providers/FeatureFlagsProvider'
import '@fontsource/inter/400.css'
import '@fontsource/inter/500.css'
import '@fontsource/inter/600.css'
import '@fontsource/montserrat/400.css'
import '@fontsource/montserrat/500.css'
import '@fontsource/montserrat/600.css'
import '@fontsource/montserrat/700.css'
import '@fontsource/playfair-display/600.css'
import '@fontsource/playfair-display/700.css'
import './styles/global.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    {/* reducedMotion="user": with the system's "reduce motion" on, Motion skips movement and
        keeps only fades, everywhere in the app. */}
    <MotionConfig reducedMotion="user">
      <FeatureFlagsProvider>
        <BrowserRouter>
          <App />
        </BrowserRouter>
      </FeatureFlagsProvider>
    </MotionConfig>
  </StrictMode>,
)
