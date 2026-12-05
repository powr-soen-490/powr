// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useContext, type MouseEvent, type ReactNode } from 'react'
import { OpenToastConnection, TOAST_CONNECTION_PATH } from '../lib/toastConnect'

// Every "Connect Toast" / "Manage connection" link. A plain click plays the plug-in screen on
// the way to the Toast connection page; Ctrl/Cmd-click, middle-click and the like keep the
// browser's normal behaviour (a new tab, for example).
export function ToastConnectLink({ className, children }: { className?: string; children: ReactNode }) {
  const open = useContext(OpenToastConnection)

  const handleClick = (event: MouseEvent<HTMLAnchorElement>) => {
    const modified = event.metaKey || event.ctrlKey || event.shiftKey || event.altKey
    if (!open || event.button !== 0 || modified) return
    event.preventDefault()
    open()
  }

  return <a className={className} href={TOAST_CONNECTION_PATH} onClick={handleClick}>{children}</a>
}
