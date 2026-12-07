// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import type { AuthUser } from '../../api/auth'
import { greeting, useFirstName } from '../../lib/profile'
import { SyncPill } from './SyncPill'

// "Good morning, Marco", with the restaurant and date above and how many tasks wait below.
export function Greeting({ user, taskCount, onAddName, onSync }: {
  user?: AuthUser
  taskCount: number
  // Opens Settings to add a first name; left out when Settings is off.
  onAddName?: () => void
  onSync?: () => void
}) {
  const firstName = useFirstName(user?.user_id) || user?.first_name || ''
  return (
    <header className="home-greeting">
      <div>
        <p className="home-kicker">
          {user?.restaurant_name && <>{user.restaurant_name} · </>}Monday, October 12
        </p>
        <h1>{firstName ? `${greeting()}, ${firstName}` : greeting()}</h1>
        {user && !firstName && onAddName && (
          <button type="button" className="link home-add-name" onClick={onAddName}>
            Add your first name
          </button>
        )}
        {taskCount > 0 && (
          <p className="subtitle">
            {taskCount} {taskCount === 1 ? 'thing needs' : 'things need'} your attention before the weekend rush.
          </p>
        )}
      </div>
      <SyncPill onSync={onSync} />
    </header>
  )
}
