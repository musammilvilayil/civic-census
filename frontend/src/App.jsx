import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { Link, Navigate, NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { api, home, when } from './api.js'
import Home from './pages/Home.jsx'
import { Login, Register } from './pages/Auth.jsx'
import Report from './pages/Report.jsx'
import Track from './pages/Track.jsx'
import Detail from './pages/Detail.jsx'
import { MyReports } from './pages/Lists.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Statistics from './pages/Statistics.jsx'
import { Categories, Users } from './pages/Admin.jsx'
import { Logo } from './components.jsx'

const Session = createContext(null)
export const useSession = () => useContext(Session)

// Anyone who is not signed in as an authority or admin is a normal user.
export const isStaff = (user) => ['authority', 'admin'].includes(user?.role)

function Bell() {
  const [items, setItems] = useState([])
  const [open, setOpen] = useState(false)
  const navigate = useNavigate()
  const location = useLocation()
  const unread = items.filter((n) => !n.read).length

  useEffect(() => {
    const load = () => api('/notifications').then(setItems).catch(() => {})
    load()
    const timer = setInterval(load, 10000)
    return () => clearInterval(timer)
  }, [location.pathname])

  useEffect(() => setOpen(false), [location.pathname])

  const toggle = () => {
    setOpen(!open)
    if (!open && unread) api('/notifications/read', { method: 'POST' }).catch(() => {})
    if (open) setItems(items.map((n) => ({ ...n, read: true })))
  }

  return (
    <div className="bell" onKeyDown={(e) => e.key === 'Escape' && setOpen(false)}>
      <button className="icon-button" onClick={toggle} aria-expanded={open} aria-label={`Notifications, ${unread} unread`}>
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
          <path d="M6 9a6 6 0 1 1 12 0c0 7 3 8 3 8H3s3-1 3-8M10 21h4" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
        {unread > 0 && <span className="badge">{unread}</span>}
      </button>
      {open && (
        <div className="popover" role="dialog" aria-label="Notifications">
          {items.length === 0 && <p className="muted pad">Nothing yet. Updates on your complaints land here.</p>}
          {items.map((n) => (
            <button key={n.id} className={`note ${n.read ? '' : 'unread'}`} onClick={() => navigate(n.complaint_id ? `/complaint/${n.complaint_id}` : '/users') /* only join requests have no complaint */}>
              <span>{n.message}</span>
              <small>{when(n.at)}</small>
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

function Header() {
  const { user, loadUser } = useSession()
  const navigate = useNavigate()
  const staff = isStaff(user)
  const links = {
    authority: [['/dashboard', 'Dashboard'], ['/statistics', 'Statistics']],
    admin: [['/dashboard', 'Dashboard'], ['/statistics', 'Statistics'], ['/users', 'People'], ['/categories', 'Categories']],
  }[user?.role] || [['/my', 'My reports'], ['/track', 'Track']]

  const logout = async () => {
    await api('/auth/logout', { method: 'POST' })
    await loadUser()
    navigate('/')
  }

  return (
    <header className="top">
      <Link to="/" className="brand"><Logo /> <span>Civic Intelligence</span></Link>
      <nav aria-label="Main">
        {links.map(([to, label]) => <NavLink key={to} to={to}>{label}</NavLink>)}
      </nav>
      <div className="top-actions">
        {user && <Bell />}
        {staff ? (
          <>
            <span className="who"><b>{user.name}</b><small>{user.role}</small></span>
            <button className="button ghost small" onClick={logout}>Sign out</button>
          </>
        ) : (
          <NavLink to="/login" className="signin">Staff sign in</NavLink>
        )}
        {!staff && <Link to="/report" className="button accent small">Report an issue</Link>}
      </div>
    </header>
  )
}

function Guard({ roles, children }) {
  const { user } = useSession()
  const location = useLocation()
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  if (roles && !roles.includes(user.role)) return <Navigate to={home[user.role]} replace />
  return children
}

/** Reporting needs no account. Staff have their own pages instead. */
function Public({ children }) {
  const { user } = useSession()
  return isStaff(user) ? <Navigate to={home[user.role]} replace /> : children
}

export default function App() {
  const [user, setUser] = useState(undefined)
  const [meta, setMeta] = useState(null)
  const [error, setError] = useState('')
  const location = useLocation()

  const loadMeta = useCallback(() => api('/meta').then(setMeta).catch((e) => setError(e.message)), [])
  const loadUser = useCallback(() => api('/auth/me').then((d) => setUser(d.user)).catch(() => setUser(null)), [])

  useEffect(() => {
    loadMeta()
    loadUser()
  }, [loadMeta, loadUser])

  // Braces matter: newer browsers return a promise from scrollTo, which React would try to call as cleanup.
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [location.pathname])

  if (error) return <p className="boot">{error}</p>
  if (user === undefined || !meta) return <p className="boot">Loading…</p>

  const staff = ['authority', 'admin']
  return (
    <Session.Provider value={{ user, setUser, loadUser, meta, loadMeta }}>
      <a href="#main" className="skip">Skip to content</a>
      <Header />
      <main id="main">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/track" element={<Track />} />
          <Route path="/report" element={<Public><Report /></Public>} />
          <Route path="/my" element={<Public><MyReports /></Public>} />
          <Route path="/complaint/:id" element={<Guard><Detail /></Guard>} />
          <Route path="/dashboard" element={<Guard roles={staff}><Dashboard /></Guard>} />
          <Route path="/statistics" element={<Guard roles={staff}><Statistics /></Guard>} />
          <Route path="/users" element={<Guard roles={['admin']}><Users /></Guard>} />
          <Route path="/categories" element={<Guard roles={['admin']}><Categories /></Guard>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </Session.Provider>
  )
}
