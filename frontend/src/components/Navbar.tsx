import { useEffect, useState } from 'react'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import api from '../api/client'
import { useAuth } from '../context/AuthContext'
import Logo from './Logo'
import ThemeToggle from './ThemeToggle'

export const ALERTS_CHANGED = 'ir:alerts-changed'
const POLL_MS = 60_000

export default function Navbar() {
  const { user, isAdmin, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [unread, setUnread] = useState(0)
  const [open, setOpen] = useState(false)

  useEffect(() => setOpen(false), [location.pathname])

  useEffect(() => {
    if (isAdmin) return
    let alive = true
    const load = () => api.get<{ unread_count: number }>('/alerts/unread-count')
      .then((r) => alive && setUnread(r.data.unread_count))
      .catch(() => undefined)
    load()
    const id = window.setInterval(load, POLL_MS)
    window.addEventListener(ALERTS_CHANGED, load)
    return () => { alive = false; window.clearInterval(id); window.removeEventListener(ALERTS_CHANGED, load) }
  }, [isAdmin, location.pathname])

  const signOut = async () => { await logout(); navigate('/login', { replace: true }) }

  return (
    <header className="topbar">
      <div className="frame">
        <Logo to={isAdmin ? '/admin' : '/'} />
        <button className="btn btn-quiet btn-sm menu-toggle" aria-expanded={open} aria-controls="main-nav"
                onClick={() => setOpen((o) => !o)}>{open ? 'Close' : 'Menu'}</button>
        <nav id="main-nav" className={`nav ${open ? 'open' : ''}`} aria-label="Main">
          {isAdmin ? (
            <NavLink to="/admin">Administration</NavLink>
          ) : (
            <>
              <NavLink to="/" end>Overview</NavLink>
              <NavLink to="/assessment">Check my risk</NavLink>
              <NavLink to="/lifestyle">Habits</NavLink>
              <NavLink to="/history">History</NavLink>
              <NavLink to="/alerts">
                Alerts{unread > 0 && <span className="count" aria-label={`${unread} unread`}>{unread}</span>}
              </NavLink>
            </>
          )}
          <NavLink to="/profile">Account</NavLink>
        </nav>
        <div className="user">
          <ThemeToggle />
          <NavLink to="/profile" className="avatar" title={user?.name} aria-label="Account">
            {(user?.name ?? '?').trim().charAt(0).toUpperCase()}
          </NavLink>
          <button className="link-btn" onClick={signOut}>Log out</button>
        </div>
      </div>
    </header>
  )
}
