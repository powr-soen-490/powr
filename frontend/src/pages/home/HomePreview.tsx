// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import type { ReactNode } from 'react'
import { ChartLineUp } from '@phosphor-icons/react'
import { ToastConnectLink } from '../../components/ToastConnectLink'

// Home's numbers before Toast is connected: an example, blurred and faded so it isn't read as
// the restaurant's own, under a note that says so. Hidden from screen readers and the keyboard.
// Only the owner can connect Toast, so anyone else is told to ask them.
export function HomePreview({
  canConnect,
  children,
}: {
  canConnect: boolean
  children: ReactNode
}) {
  return (
    <section className="home-preview" aria-labelledby="home-preview-title">
      <div className="home-preview-content" aria-hidden="true" inert>
        {children}
      </div>
      <div className="home-preview-note card">
        <span className="home-preview-icon" aria-hidden="true">
          <ChartLineUp size={26} weight="duotone" />
        </span>
        <h2 id="home-preview-title">Your numbers show up here</h2>
        <p className="label">
          Once Toast is connected, POWR fills Home with your forecast, this week's orders and what
          you saved. Behind this is an example.
        </p>
        {canConnect ? (
          <ToastConnectLink className="btn btn-primary">Connect Toast</ToastConnectLink>
        ) : (
          <p className="label">Ask the restaurant owner to connect Toast.</p>
        )}
      </div>
    </section>
  )
}
