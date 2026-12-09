// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { TransitionLink } from '../components/TransitionLink'
import type { AuthUser } from '../api/auth'
import AuthLayout from '../components/auth/AuthLayout'
import { SetupSteps } from '../components/auth/SetupSteps'
import { SETTINGS_LINK } from '../layout/navigation'
import { APP_PATH } from '../lib/routes'
import {
  CredentialsForm,
  DisconnectControl,
  ErrorBox,
  ImportNextStep,
  StatusBanner,
} from './toast-settings/ToastParts'
import { useToastConnection } from './toast-settings/useToastConnection'
import './ToastSettings.css'

export function ToastSettings({ user }: { user: AuthUser }) {
  const owner = user.role === 'owner'
  const toast = useToastConnection(owner)
  const { loading, loaded, busy, connected, needsReconnect } = toast

  return (
    <AuthLayout
      title="Toast connection"
      subtitle="Paste your Toast API keys. POWR finds your restaurant and imports your sales."
      aside={<SetupSteps current={3} />}
      logoHref={APP_PATH}
      error={null}
      footer={null}
      backLink={
        <TransitionLink className="btn btn-ghost" to={APP_PATH} state={SETTINGS_LINK}>
          ‹ Back to Settings
        </TransitionLink>
      }
    >
      {!owner ? (
        <p>Only restaurant owners can view or change POS credentials.</p>
      ) : (
        <>
          <StatusBanner
            loading={loading}
            loaded={loaded}
            connected={connected}
            needsReconnect={needsReconnect}
            place={toast.connection?.location_name ?? null}
            justConnected={toast.justConnected}
          />
          {loaded && needsReconnect && (
            <p className="toast-error" role="alert">
              Toast rejected the saved client ID or secret. Enter working ones below to reconnect.
            </p>
          )}
          {toast.error && (
            <ErrorBox
              error={toast.error}
              onRetry={loaded ? undefined : toast.reload}
              retrying={loading}
            />
          )}
          {toast.notice && (
            <p className="toast-notice" role="status">
              {toast.notice}
            </p>
          )}
          <CredentialsForm
            clientId={toast.clientId}
            onClientId={toast.setClientId}
            clientSecret={toast.clientSecret}
            onClientSecret={toast.setClientSecret}
            connected={connected}
            busy={busy}
            disabled={loading || busy || !loaded}
            onSubmit={() => void toast.connect()}
          />
          {toast.connection && (
            <DisconnectControl
              busy={busy}
              disabled={loading || !loaded}
              onConfirm={toast.disconnect}
            />
          )}
          {loaded && connected && !needsReconnect && <ImportNextStep />}
        </>
      )}
    </AuthLayout>
  )
}
