// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import App from './App.tsx'
import { FeatureFlagsProvider } from './providers/FeatureFlagsProvider'
import '@fontsource/montserrat/400.css'
import '@fontsource/montserrat/500.css'
import '@fontsource/montserrat/600.css'
import '@fontsource/montserrat/700.css'
import '@fontsource/playfair-display/600.css'
import '@fontsource/playfair-display/700.css'
import './styles/global.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <FeatureFlagsProvider>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </FeatureFlagsProvider>
  </StrictMode>,
)
