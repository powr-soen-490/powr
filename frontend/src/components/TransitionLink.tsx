// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import type { MouseEvent } from 'react'
import { Link, useNavigate, type LinkProps } from 'react-router'
import { withRouteTransition } from '../lib/motion'

// A router link whose navigation runs in a view transition, so named elements (such as the
// brand panel on the login and sign-up pages) animate to their new place. React Router's own
// `viewTransition` prop only works with a data router; the app uses <BrowserRouter>.
// Ctrl/Cmd-click, middle-click and the like keep the browser's normal behaviour.
export function TransitionLink({ to, state, replace, onClick, ...props }: LinkProps) {
  const navigate = useNavigate()

  const handleClick = (event: MouseEvent<HTMLAnchorElement>) => {
    onClick?.(event)
    const modified = event.metaKey || event.ctrlKey || event.shiftKey || event.altKey
    if (event.defaultPrevented || event.button !== 0 || modified || props.target) return
    event.preventDefault()
    withRouteTransition(() => {
      void navigate(to, { state, replace })
    })
  }

  return <Link to={to} state={state} replace={replace} onClick={handleClick} {...props} />
}
