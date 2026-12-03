import { useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import {
  BookOpenCheck, ChevronLeft, FileSearch, Files, Gauge, History, Layers3,
  Library, Menu, MessageSquareText, Microscope, Settings2, ShieldCheck, Sparkles, X,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'

const links = [
  { to: '/', label: 'Dashboard', icon: Gauge, end: true },
  { to: '/upload', label: 'Upload papers', icon: Files },
  { to: '/library', label: 'My research papers', icon: Library },
  { to: '/analysis', label: 'Paper analysis', icon: FileSearch },
  { to: '/compare', label: 'Paper comparison', icon: Layers3 },
  { to: '/gaps', label: 'Research gap finder', icon: Microscope },
  { to: '/literature-review', label: 'Literature review', icon: BookOpenCheck },
  { to: '/ask', label: 'Ask your papers', icon: MessageSquareText },
  { to: '/history', label: 'Research history', icon: History },
  { to: '/evaluation', label: 'Evaluation dashboard', icon: ShieldCheck },
  { to: '/settings', label: 'Settings', icon: Settings2 },
]

export default function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false)
  const location = useLocation()
  const { user, signOut } = useAuth()
  const active = links.find((link) => link.end ? location.pathname === link.to : location.pathname.startsWith(link.to))

  return (
    <div className="app-frame">
      {mobileOpen && <button className="mobile-scrim" onClick={() => setMobileOpen(false)} aria-label="Close navigation" />}
      <aside className={`sidebar ${mobileOpen ? 'sidebar-open' : ''}`}>
        <div className="sidebar-brand-row">
          <a className="brand" href="/"><span className="brand-mark"><BookOpenCheck size={19} /></span><span>ResearchMate <strong>AI</strong></span></a>
          <button className="icon-button sidebar-close" onClick={() => setMobileOpen(false)} aria-label="Close menu"><X size={18} /></button>
        </div>
        <div className="workspace-label">WORKSPACE</div>
        <nav className="side-nav">
          {links.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} onClick={() => setMobileOpen(false)} className={({ isActive }) => `nav-link ${isActive ? 'nav-link-active' : ''}`}>
              <Icon size={17} strokeWidth={1.8} /><span>{label}</span>{label === 'Upload papers' && <span className="nav-plus">+</span>}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="privacy-note"><ShieldCheck size={16} /><span>Your papers stay private to your account.</span></div>
          <div className="profile-row">
            <span className="avatar">{user?.email?.[0]?.toUpperCase() || 'R'}</span>
            <span className="profile-email" title={user?.email}>{user?.email}</span>
            <button className="icon-button signout-button" onClick={signOut} title="Sign out"><ChevronLeft size={17} /></button>
          </div>
        </div>
      </aside>

      <div className="main-column">
        <header className="app-topbar">
          <button className="icon-button mobile-menu" onClick={() => setMobileOpen(true)} aria-label="Open navigation"><Menu size={19} /></button>
          <div className="breadcrumbs"><span>ResearchMate</span><span className="crumb-slash">/</span><strong>{active?.label || 'Workspace'}</strong></div>
          <div className="topbar-right"><span className="secure-indicator"><span className="secure-dot" />Private workspace</span><span className="top-avatar">{user?.email?.[0]?.toUpperCase() || 'R'}</span></div>
        </header>
        <main className="content-area"><Outlet /></main>
        <footer className="app-footer"><span><Sparkles size={13} /> ResearchMate AI</span><span>Evidence first. Clearer research.</span></footer>
      </div>
    </div>
  )
}
