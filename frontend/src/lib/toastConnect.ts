// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { createContext } from 'react'

export const TOAST_CONNECTION_PATH = '/settings/pos'

// Opens the Toast connection page behind the plug-in screen (App.tsx). Null outside the app,
// for example in a page test: the link then works as a plain link.
export const OpenToastConnection = createContext<(() => void) | null>(null)
