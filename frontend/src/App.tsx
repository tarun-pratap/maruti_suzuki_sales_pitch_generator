import { lazy, Suspense, type ReactNode } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { rolesOf, useMe } from './api/hooks'
import { Loading, Shell } from './components/Shell'
import { LoginPage } from './pages/LoginPage'
import { HomePage } from './pages/HomePage'
import { CapturePage } from './pages/CapturePage'
import { MatchesPage } from './pages/MatchesPage'
import { StaffPresentationPage } from './pages/StaffPresentationPage'
import { PublicCarPage } from './pages/PublicCarPage'
import { PublicProposalPage } from './pages/PublicProposalPage'

// Back-office pages and the camera scanner load on demand; the showroom path stays small.
const ImportsPage = lazy(() => import('./pages/ImportsPage').then((m) => ({ default: m.ImportsPage })))
const ReviewPage = lazy(() => import('./pages/ReviewPage').then((m) => ({ default: m.ReviewPage })))
const ManagerPage = lazy(() => import('./pages/ManagerPage').then((m) => ({ default: m.ManagerPage })))
const AdminPage = lazy(() => import('./pages/AdminPage').then((m) => ({ default: m.AdminPage })))
const QrPage = lazy(() => import('./pages/QrPage').then((m) => ({ default: m.QrPage })))
const ScanPage = lazy(() => import('./pages/ScanPage').then((m) => ({ default: m.ScanPage })))
const ResearchPage = lazy(() => import('./pages/ResearchPage').then((m) => ({ default: m.ResearchPage })))

function RequireStaff({ children, bare }: { children: ReactNode; bare?: boolean }) {
  const { data: me, isLoading } = useMe()
  const loc = useLocation()
  if (isLoading) return <Loading />
  if (!me) return <Navigate to={`/login?next=${encodeURIComponent(loc.pathname + loc.search)}`} replace />
  const body = <Suspense fallback={<Loading />}>{children}</Suspense>
  return bare ? body : <Shell>{body}</Shell>
}

function HomeRoute() {
  const { data: me } = useMe()
  const roles = rolesOf(me)
  if (!roles.has('dse') && !roles.has('dealer_manager')) {
    if (roles.has('inventory_reviewer')) return <Navigate to="/review" replace />
    if (roles.has('platform_admin')) return <Navigate to="/admin" replace />
  }
  return <HomePage />
}

function NotFound() {
  const { t } = useTranslation()
  return <div className="page"><p>{t('app.notFound')}</p></div>
}

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      {/* Public, anonymous surfaces: no staff chrome, no staff data. */}
      <Route path="/c/:token" element={<PublicCarPage />} />
      <Route path="/p/:token" element={<PublicProposalPage />} />
      <Route path="/" element={<RequireStaff><HomeRoute /></RequireStaff>} />
      <Route path="/visits/:visitId/needs" element={<RequireStaff><CapturePage /></RequireStaff>} />
      <Route path="/visits/:visitId/matches" element={<RequireStaff><MatchesPage /></RequireStaff>} />
      <Route path="/visits/:visitId/cars/:vehicleId" element={<RequireStaff bare><StaffPresentationPage /></RequireStaff>} />
      <Route path="/vehicles/:vehicleId/research" element={<RequireStaff><ResearchPage /></RequireStaff>} />
      <Route path="/imports" element={<RequireStaff><ImportsPage /></RequireStaff>} />
      <Route path="/review" element={<RequireStaff><ReviewPage /></RequireStaff>} />
      <Route path="/manager" element={<RequireStaff><ManagerPage /></RequireStaff>} />
      <Route path="/admin" element={<RequireStaff><AdminPage /></RequireStaff>} />
      <Route path="/qr" element={<RequireStaff><QrPage /></RequireStaff>} />
      <Route path="/scan" element={<RequireStaff><ScanPage /></RequireStaff>} />
      <Route path="*" element={<NotFound />} />
    </Routes>
  )
}
