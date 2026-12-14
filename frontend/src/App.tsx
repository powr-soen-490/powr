// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useCallback, useEffect, useState, type ReactNode, type Ref } from 'react'
import { AnimatePresence, motion, useIsPresent } from 'motion/react'
import { Navigate, Route, Routes, useLocation, useNavigate } from 'react-router'
import { useFlags, useFlagsmithLoading } from '@flagsmith/flagsmith/react'
import './styles/tokens.css'
import './styles/global.css'
import './styles/motion.css'
import './styles/motion.screens.css'
import { fetchCurrentUser, type AuthUser } from './api/auth'
import { Sidebar } from './layout/Sidebar'
import { MobileNav } from './layout/MobileNav'
import { APP_PATH, POS_SETTINGS_PATH, toAppPath } from './lib/routes'
import { PHONE_QUERY, useMediaQuery } from './lib/useMediaQuery'
import { useAppliedTheme } from './lib/theme'
import { prefersReducedMotion } from './lib/motion'
import { OpenToastConnection } from './lib/toastConnect'
import {
  getVisibleNavigation,
  PAGE_FLAG_NAMES,
  readDashboardLinkState,
  type PageId,
  type SettingsView,
} from './layout/navigation'
import { ToastProvider } from './components/Toast'
import { PowrLoader } from './components/PowrLoader'
import { WelcomeScreen } from './components/WelcomeScreen'
import { PlugInScreen } from './components/PlugInScreen'
import { MockDataProvider } from './mocks/MockDataProvider'
import { Home } from './pages/Home'
import { RecommendedOrders } from './pages/RecommendedOrders'
import { Forecast } from './pages/Forecast'
import { MenuMapping } from './pages/MenuMapping'
import { Inventory } from './pages/Inventory'
import { Settings } from './pages/Settings'
import { Team } from './pages/Team'
import { AccessRequests } from './pages/AccessRequests'
import { Login } from './pages/Login'
import { ForgotPassword } from './pages/ForgotPassword'
import { ResetPassword } from './pages/ResetPassword'
import { Signup } from './pages/Signup'
import { ToastSettings } from './pages/ToastSettings'
import { SetupFlow } from './pages/setup/SetupFlow'
import { LandingPage } from './pages/landing/LandingPage'
import { readSetupFinished } from './lib/setupProgress'

const SETUP_PATH = '/setup'

// One dashboard page. It slides in; when the user moves on, it slides up and fades while the
// next page appears, and is hidden from screen readers and the keyboard as it leaves.
function PageView({ children, ref }: { children: ReactNode; ref?: Ref<HTMLDivElement> }) {
  const isPresent = useIsPresent()
  return (
    <motion.div
      ref={ref}
      className="page-view"
      aria-hidden={isPresent ? undefined : true}
      inert={!isPresent}
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8, transition: { duration: 0.15 } }}
      transition={{ duration: 0.3, delay: 0.1, ease: [0.22, 1, 0.36, 1] }}
    >
      {children}
    </motion.div>
  )
}

// The pages whose feature flag is on, in navigation order.
function useEnabledPages(user: AuthUser) {
  const flags = useFlags(PAGE_FLAG_NAMES)
  const navigation = getVisibleNavigation((flag) => flags[flag]?.enabled ?? false)
    .filter(({ id }) => id !== 'team' || user.role === 'owner')
    .filter(({ id }) => id !== 'accessRequests' || user.is_platform_admin === true)
    .filter(({ id }) => user.restaurant_id !== null || id === 'accessRequests')
  const enabledPages = new Set(navigation.map(({ id }) => id))
  const isPageEnabled = (pageId: PageId) => enabledPages.has(pageId)
  return { navigation, enabledPages, isPageEnabled }
}

// The page on screen and its Settings view. A link can ask to open a given page first (see
// DashboardLinkState). It only sets the starting page, so moving around afterwards works as usual.
function useCurrentPage() {
  const opening = readDashboardLinkState(useLocation().state)
  const [page, setPage] = useState<PageId>(opening?.page ?? 'home')
  const [settingsView, setSettingsView] = useState<SettingsView>(opening?.settingsView ?? 'main')
  // Counts page visits, so each visit animates in as a fresh page (even when going back to a
  // page that is still fading out).
  const [visit, setVisit] = useState(0)
  // Moving to a page always shows its main view, even after a link opened Import directly.
  // Clicking the page you're already on does nothing, so unsaved edits on it are kept.
  const goTo = (nextPage: PageId) => {
    if (nextPage === page) return
    setSettingsView('main')
    setPage(nextPage)
    setVisit((count) => count + 1)
  }

  const openSettings = (view: SettingsView) => {
    setSettingsView(view)
    setPage('settings')
  }

  return { page, settingsView, visit, goTo, openSettings }
}

function RouteProgress() {
  return (
    <motion.div
      className="route-progress"
      aria-hidden="true"
      initial={{ scaleX: 0, opacity: 1 }}
      animate={{ scaleX: 1, opacity: 0 }}
      transition={{
        scaleX: { duration: 0.5, ease: 'easeOut' },
        opacity: { delay: 0.45, duration: 0.3 },
      }}
    />
  )
}

function NoPagesEnabled() {
  return (
    <section className="card" role="status">
      No pages are enabled for this environment.
    </section>
  )
}

function Dashboard({ user, onLoggedOut }: { user: AuthUser; onLoggedOut: () => void }) {
  useAppliedTheme()
  const navigate = useNavigate()
  const { page, settingsView, visit, goTo, openSettings } = useCurrentPage()
  const loading = useFlagsmithLoading()
  const phone = useMediaQuery(PHONE_QUERY)
  const Nav = phone ? MobileNav : Sidebar
  const { navigation, enabledPages, isPageEnabled } = useEnabledPages(user)
  const selectedPage = navigation.some((item) => item.id === page)
    ? page
    : (navigation[0]?.id ?? null)

  const openPage = (nextPage: PageId) => {
    if (isPageEnabled(nextPage)) goTo(nextPage)
  }

  // Settings, with the delivery address form open and in view.
  const openAddress = () => openSettings('restaurant')

  const pages: Record<PageId, ReactNode> = {
    home: (
      <Home
        user={user}
        onNavigate={goTo}
        enabledPages={enabledPages}
        onOpenSalesImport={enabledPages.has('settings') ? () => openSettings('pos') : undefined}
        onOpenAddress={enabledPages.has('settings') ? openAddress : undefined}
        onContinueSetup={(step) => void navigate(SETUP_PATH, { state: step ? { step } : null })}
      />
    ),
    orders: <RecommendedOrders />,
    forecast: <Forecast onNavigate={goTo} />,
    menu: <MenuMapping />,
    inventory: <Inventory onOpenRestaurantDetails={openAddress} />,
    team: <Team user={user} />,
    settings: <Settings initialView={settingsView} user={user} />,
    accessRequests: <AccessRequests />,
  }

  if (loading?.isLoading) {
    return <PowrLoader message="Getting your dashboard ready…" />
  }

  return (
    <MockDataProvider>
      <ToastProvider>
        <div className={phone ? 'app app-phone' : 'app'}>
          {/* The sidebar on wider screens; a top bar and bottom tabs on a phone. */}
          <Nav
            page={selectedPage}
            items={navigation}
            onNavigate={openPage}
            user={user}
            onLoggedOut={onLoggedOut}
          />
          <main className="content">
            {/* A gold line runs across the top each time the page changes. */}
            <RouteProgress key={`${selectedPage ?? 'none'}-${visit}`} />
            {loading?.error && (
              <p role="alert">
                Feature flags could not be refreshed. Disabled pages remain hidden.
              </p>
            )}
            {/* The old page slides up and fades while the new one slides in (popLayout: the new
                page is on screen at once, the old one leaves on top of it). */}
            <AnimatePresence mode="popLayout" initial={false}>
              <PageView key={`${selectedPage ?? 'none'}-${visit}`}>
                {selectedPage ? pages[selectedPage] : <NoPagesEnabled />}
              </PageView>
            </AnimatePresence>
          </main>
        </div>
      </ToastProvider>
    </MockDataProvider>
  )
}

// Who goes through the setup flow: an account without a restaurant yet, which must add one first,
// and an owner who hasn't finished or skipped it.
function needsSetup(user: AuthUser): boolean {
  if (user.restaurant_id === null) return user.is_platform_admin !== true
  return user.role === 'owner' && !readSetupFinished(user.user_id)
}

// Bookmarks and links from before the move keep working, including any page they asked to open.
function RedirectToApp() {
  const { pathname, search, hash, state } = useLocation()
  return <Navigate to={{ pathname: toAppPath(pathname), search, hash }} state={state} replace />
}

function AppRoute({ user, onLoggedOut }: { user: AuthUser | null; onLoggedOut: () => void }) {
  if (!user) return <Navigate to="/login" replace />
  if (user.restaurant_id === null && user.is_platform_admin !== true) {
    return <Navigate to={SETUP_PATH} replace />
  }
  return <Dashboard user={user} onLoggedOut={onLoggedOut} />
}

function SetupRoute({
  user,
  onUserChange,
  onLoggedOut,
}: {
  user: AuthUser | null
  onUserChange: (user: AuthUser) => void
  onLoggedOut: () => void
}) {
  if (!user) return <Navigate to="/login" replace />
  if (user.is_platform_admin === true && user.restaurant_id === null) {
    return <Navigate to={APP_PATH} replace />
  }
  if (user.role === 'owner' || user.restaurant_id === null) {
    return (
      <SetupFlow
        key={user.user_id}
        user={user}
        onUserChange={onUserChange}
        onLoggedOut={onLoggedOut}
      />
    )
  }
  return <Navigate to={APP_PATH} replace />
}

function PosSettingsRoute({ user }: { user: AuthUser | null }) {
  if (!user) return <Navigate to="/login" replace />
  if (user.restaurant_id === null) return <Navigate to={SETUP_PATH} replace />
  return <ToastSettings key={user.restaurant_id} user={user} />
}

function LoginRoute({
  user,
  landing,
  onLoggedIn,
}: {
  user: AuthUser | null
  landing: string
  onLoggedIn: (user: AuthUser) => void
}) {
  return user ? <Navigate to={landing} replace /> : <Login onLoggedIn={onLoggedIn} />
}

function SignupRoute({
  user,
  landing,
  onSignedUp,
}: {
  user: AuthUser | null
  landing: string
  onSignedUp: (user: AuthUser) => void
}) {
  return user ? <Navigate to={landing} replace /> : <Signup onSignedUp={onSignedUp} />
}

// After logging in or signing up, the welcome screen covers the form before the dashboard
// replaces it (see WelcomeScreen). Skipped with "reduce motion".
interface Welcome {
  user: AuthUser
  title: string
}

function App() {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [checkingSession, setCheckingSession] = useState(true)
  const [welcome, setWelcome] = useState<Welcome | null>(null)
  // The plug-in screen on the way to the Toast connection page (see PlugInScreen).
  const [plugging, setPlugging] = useState(false)
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const openToastConnection = useCallback(() => {
    if (prefersReducedMotion()) void navigate(POS_SETTINGS_PATH)
    else setPlugging(true)
  }, [navigate])

  // Where signing up or logging in lands (see needsSetup).
  const [landing, setLanding] = useState(APP_PATH)

  const signIn = (title: string) => (nextUser: AuthUser) => {
    setLanding(needsSetup(nextUser) ? SETUP_PATH : APP_PATH)
    if (prefersReducedMotion()) setUser(nextUser)
    else setWelcome({ user: nextUser, title })
  }

  // On a full page load, restore the user from the session cookie before routing,
  // so protected routes don't redirect to /login while the check is in flight.
  useEffect(() => {
    let cancelled = false
    void fetchCurrentUser().then((currentUser) => {
      if (cancelled) return
      // Keep a user who logged in while the check was in flight.
      setUser((existing) => existing ?? currentUser)
      setCheckingSession(false)
    })
    return () => {
      cancelled = true
    }
  }, [])

  // The landing page shows at once, as for a signed-out visitor, and swaps in the Profile menu
  // when the check answers: a slow server never keeps visitors on the loader.
  if (checkingSession && pathname !== '/') {
    return <PowrLoader />
  }

  return (
    <OpenToastConnection value={openToastConnection}>
      <Routes>
        <Route
          path="/login"
          element={<LoginRoute user={user} landing={landing} onLoggedIn={signIn('Welcome back')} />}
        />
        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/reset-password" element={<ResetPassword onReset={() => setUser(null)} />} />
        <Route
          path="/signup"
          element={
            <SignupRoute user={user} landing={landing} onSignedUp={signIn('Welcome to POWR')} />
          }
        />
        <Route
          path={APP_PATH}
          element={<AppRoute user={user} onLoggedOut={() => setUser(null)} />}
        />
        <Route
          path={SETUP_PATH}
          element={
            <SetupRoute user={user} onUserChange={setUser} onLoggedOut={() => setUser(null)} />
          }
        />
        <Route path={POS_SETTINGS_PATH} element={<PosSettingsRoute user={user} />} />
        {/* The public landing page, for visitors and signed-in users alike. */}
        <Route path="/" element={<LandingPage user={user} onLoggedOut={() => setUser(null)} />} />
        <Route path="/settings/pos" element={<RedirectToApp />} />
        <Route path="*" element={<Navigate to={APP_PATH} replace />} />
      </Routes>
      <AnimatePresence>
        {welcome && (
          <WelcomeScreen
            key="welcome"
            title={welcome.title}
            name={welcome.user.restaurant_name ?? undefined}
            onCovered={() => setUser(welcome.user)}
            onDone={() => setWelcome(null)}
          />
        )}
      </AnimatePresence>
      <AnimatePresence>
        {plugging && (
          <PlugInScreen
            key="plug-in"
            onCovered={() => void navigate(POS_SETTINGS_PATH)}
            onDone={() => setPlugging(false)}
          />
        )}
      </AnimatePresence>
    </OpenToastConnection>
  )
}

export default App
