// Route map (SDD Presentation Layer). Pages are code-split and lazy-loaded
// to keep the initial bundle small (SDD §11.1).
//   /login /register        public
//   /                       Dashboard
//   /assessment             UC-01 Risk Prediction
//   /lifestyle              UC-02 Lifestyle + Recommendations
//   /history                UC-03 History
//   /alerts                 UC-05 Smart Alerts
//   /profile                Account settings, data export, deletion
//   /admin                  Health Administrator console (role: admin)
import { lazy, Suspense, type ReactNode } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import ErrorBoundary from './components/ErrorBoundary'
import Navbar from './components/Navbar'
import { Loading } from './components/Shared'
import { useAuth } from './context/AuthContext'

const Landing = lazy(() => import('./pages/Landing'))
const Login = lazy(() => import('./pages/Login'))
const Register = lazy(() => import('./pages/Register'))
const Dashboard = lazy(() => import('./pages/Dashboard'))
const Assessment = lazy(() => import('./pages/Assessment'))
const Lifestyle = lazy(() => import('./pages/Lifestyle'))
const History = lazy(() => import('./pages/History'))
const Alerts = lazy(() => import('./pages/Alerts'))
const Profile = lazy(() => import('./pages/Profile'))
const Admin = lazy(() => import('./pages/Admin'))

function Protected({ children, admin = false }: { children: ReactNode; admin?: boolean }) {
  const { isAuthed, isAdmin } = useAuth()
  const location = useLocation()
  if (!isAuthed) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  if (admin && !isAdmin) return <Navigate to="/" replace />
  return <>{children}</>
}

function Home() {
  const { isAuthed, isAdmin } = useAuth()
  if (!isAuthed) return <Landing />
  if (isAdmin) return <Navigate to="/admin" replace />
  return <Dashboard />
}

function PublicOnly({ children }: { children: ReactNode }) {
  const { isAuthed, isAdmin } = useAuth()
  if (isAuthed) return <Navigate to={isAdmin ? '/admin' : '/'} replace />
  return <>{children}</>
}

export default function App() {
  const { ready, isAuthed } = useAuth()
  if (!ready) return <div className="boot"><Loading label="Opening your session" /></div>

  return (
    <>
      <a href="#main" className="skip-link">Skip to content</a>
      {isAuthed && <Navbar />}
      <main id="main">
        <ErrorBoundary>
          <Suspense fallback={<div className="page"><Loading /></div>}>
            <Routes>
              <Route path="/login" element={<PublicOnly><Login /></PublicOnly>} />
              <Route path="/register" element={<PublicOnly><Register /></PublicOnly>} />
              <Route path="/" element={<Home />} />
              <Route path="/assessment" element={<Protected><Assessment /></Protected>} />
              <Route path="/lifestyle" element={<Protected><Lifestyle /></Protected>} />
              <Route path="/history" element={<Protected><History /></Protected>} />
              <Route path="/alerts" element={<Protected><Alerts /></Protected>} />
              <Route path="/profile" element={<Protected><Profile /></Protected>} />
              <Route path="/admin" element={<Protected admin><Admin /></Protected>} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </ErrorBoundary>
      </main>
    </>
  )
}
