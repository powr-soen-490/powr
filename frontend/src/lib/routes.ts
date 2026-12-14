// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// The dashboard lives under /app so that / is free for the landing page.
export const APP_PATH = '/app'
export const POS_SETTINGS_PATH = `${APP_PATH}/settings/pos`

// Where an old dashboard link (from before the move under /app) now points.
export function toAppPath(pathname: string): string {
  return pathname === '/' ? APP_PATH : `${APP_PATH}${pathname}`
}
