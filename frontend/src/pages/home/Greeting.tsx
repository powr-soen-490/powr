// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import type { AuthUser } from '../../api/auth'
import { greeting, useFirstName } from '../../lib/profile'
import { SyncPill } from './SyncPill'

// "Good morning, Marco", with the restaurant and date above and how many tasks wait below.
// Until Toast is connected (toastConnected false), it says the numbers below are an example, and
// the setup reminder's first step stands in for the sync status. While that is being checked
// (undefined), the task count waits.
export function Greeting({
  user,
  taskCount,
  toastConnected,
  onSync,
}: {
  user?: AuthUser
  taskCount: number
  toastConnected: boolean | null | undefined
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
        {toastConnected === false ? (
          <p className="subtitle">Finish setting up and Home fills in with your own numbers.</p>
        ) : (
          toastConnected !== undefined &&
          taskCount > 0 && (
            <p className="subtitle">
              {taskCount} {taskCount === 1 ? 'thing needs' : 'things need'} your attention before
              the weekend rush.
            </p>
          )
        )}
      </div>
      {toastConnected !== false && <SyncPill onSync={onSync} />}
    </header>
  )
}
