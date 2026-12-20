import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import {
  Activity,
  BarChart3,
  Boxes,
  ClipboardList,
  GitFork,
  HeartHandshake,
  LayoutDashboard,
  LogOut,
  MapPin,
  Menu,
  PlusCircle,
  Snowflake,
  Truck,
  X,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { ROLE } from '../constants/enums'
import { WarmLinkLogo } from '../components'

const ROLE_LABELS = {
  [ROLE.REQUESTER]: 'Requester',
  [ROLE.DONOR]: 'Donor',
  [ROLE.NGO]: 'NGO Coordinator',
  [ROLE.VOLUNTEER]: 'Volunteer',
}

const NAV_BY_ROLE = {
  [ROLE.REQUESTER]: [
    { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard, end: true },
    { to: '/requests/new', label: 'Create Request', icon: PlusCircle },
    { to: '/requests', label: 'My Requests', icon: ClipboardList, end: true },
  ],
  [ROLE.DONOR]: [
    { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard, end: true },
    { to: '/donations/new', label: 'Donate Essentials', icon: PlusCircle },
    { to: '/donations', label: 'My Donations', icon: HeartHandshake, end: true },
    { to: '/impact', label: 'Donation Impact', icon: BarChart3 },
    { to: '/inventory', label: 'Inventory', icon: Boxes },
  ],
  [ROLE.NGO]: [
    { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard, end: true },
    { to: '/ngo/requests', label: 'Requests', icon: ClipboardList },
    { to: '/inventory', label: 'Inventory', icon: Boxes },
    { to: '/allocation', label: 'Allocation', icon: GitFork },
    { to: '/delivery-management', label: 'Delivery Management', icon: Truck },
    { to: '/map', label: 'Live Map', icon: MapPin },
    { to: '/analytics', label: 'Analytics', icon: BarChart3 },
    { to: '/audit', label: 'Audit Log', icon: Activity },
  ],
  [ROLE.VOLUNTEER]: [
    { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard, end: true },
    { to: '/deliveries', label: 'My Deliveries', icon: Truck },
    { to: '/map', label: 'Live Map', icon: MapPin },
  ],
}

const ROUTE_TITLES = {
  '/dashboard': 'Dashboard',
  '/ngo/requests': 'Requests Management',
  '/requests': 'My Requests',
  '/requests/new': 'Create Request',
  '/donations': 'My Donations',
  '/donations/new': 'Donate Essentials',
  '/impact': 'Donation Impact',
  '/inventory': 'Inventory',
  '/allocation': 'Allocation',
  '/delivery-management': 'Delivery Management',
  '/map': 'Live Map',
  '/analytics': 'Analytics',
  '/audit': 'Audit Log',
  '/deliveries': 'My Deliveries',
}

function getInitials(name) {
  if (!name) return 'WL'
  const parts = name.trim().split(/\s+/)
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase()
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase()
}

export default function AppLayout() {
  const { user, logout } = useAuth()
  const { pathname } = useLocation()
  const [mobileOpen, setMobileOpen] = useState(false)

  const navItems = NAV_BY_ROLE[user.role] || [
    { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard, end: true },
  ]
  const pageTitle = ROUTE_TITLES[pathname] || 'WarmLink'
  const roleLabel = ROLE_LABELS[user.role] || user.role
  const initials = getInitials(user.name)

  useEffect(() => {
    if (!mobileOpen) return undefined
    const onKeyDown = (event) => {
      if (event.key === 'Escape') setMobileOpen(false)
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [mobileOpen])

  const navLinkClass = ({ isActive }) =>
    [
      'flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors duration-150',
      'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-wl-orange',
      isActive
        ? 'bg-wl-orange text-white shadow-xs'
        : 'text-slate-300 hover:bg-wl-navy-secondary hover:text-white',
    ].join(' ')

  const sidebarContent = (onNavigate) => (
    <div className="flex h-full flex-col bg-wl-navy text-white">
      {/* Brand header */}
      <div className="border-b border-white/10 px-5 py-5">
        <WarmLinkLogo size="md" tone="dark" />
        <div className="mt-2.5 flex items-center gap-1.5 text-xs text-slate-300">
          <Snowflake className="h-3.5 w-3.5 text-wl-orange" aria-hidden="true" />
          <span>Winter Relief Portal</span>
        </div>
      </div>

      {/* Role-based navigation */}
      <nav
        className="flex-1 space-y-1.5 overflow-y-auto px-3 py-5"
        aria-label="Sidebar navigation"
      >
        {navItems.map((item) => {
          const Icon = item.icon
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={onNavigate}
              className={navLinkClass}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span className="truncate">{item.label}</span>
            </NavLink>
          )
        })}
      </nav>

      {/* User profile & Logout */}
      <div className="border-t border-white/10 p-4">
        <div className="flex items-center gap-3 rounded-xl bg-wl-navy-secondary/80 px-3 py-2.5">
          <div
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-wl-orange text-xs font-bold text-white"
            aria-hidden="true"
          >
            {initials}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-white">
              {user.name}
            </p>
            <p className="truncate text-xs text-slate-300">
              {user.organization || roleLabel}
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={logout}
          className="mt-3 flex w-full items-center justify-center gap-2 rounded-xl border border-white/15 bg-white/5 px-3.5 py-2 text-sm font-medium text-slate-200 transition-colors hover:bg-white/10 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-wl-orange"
        >
          <LogOut className="h-4 w-4" aria-hidden="true" />
          <span>Logout</span>
        </button>
      </div>
    </div>
  )

  return (
    <div className="min-h-screen bg-wl-bg text-wl-text">
      {/* Desktop fixed sidebar */}
      <aside className="hidden lg:fixed lg:inset-y-0 lg:left-0 lg:z-30 lg:flex lg:w-64 lg:flex-col">
        {sidebarContent(undefined)}
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-50 flex lg:hidden"
          role="dialog"
          aria-modal="true"
          aria-label="Mobile navigation"
        >
          <div
            className="fixed inset-0 bg-wl-navy/50"
            aria-hidden="true"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 flex w-72 max-w-[85vw] flex-col shadow-wl-modal">
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              aria-label="Close navigation menu"
              className="absolute top-4 right-4 rounded-lg p-1.5 text-slate-300 transition-colors hover:bg-white/10 hover:text-white"
            >
              <X className="h-5 w-5" aria-hidden="true" />
            </button>
            {sidebarContent(() => setMobileOpen(false))}
          </aside>
        </div>
      )}

      {/* Main content shell */}
      <div className="flex min-h-screen flex-col lg:pl-64">
        <header className="sticky top-0 z-20 border-b border-wl-border bg-white/95 backdrop-blur-xs">
          <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6 lg:px-8">
            <div className="flex min-w-0 items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                aria-label="Open navigation menu"
                aria-expanded={mobileOpen}
                className="rounded-lg border border-wl-border p-2 text-wl-navy transition-colors hover:bg-slate-50 lg:hidden"
              >
                <Menu className="h-5 w-5" aria-hidden="true" />
              </button>

              <div className="min-w-0">
                <p className="text-xs font-medium text-wl-text-subtle">
                  WarmLink · {roleLabel}
                </p>
                <p className="truncate text-sm font-semibold text-wl-navy sm:text-base">
                  {pageTitle}
                </p>
              </div>
            </div>

            <div className="flex shrink-0 items-center gap-3">
              <span className="hidden rounded-full border border-wl-border bg-wl-bg-subtle px-3 py-1 text-xs font-medium text-wl-navy sm:inline-block">
                {roleLabel}
              </span>
              <span className="hidden text-sm font-medium text-wl-text-muted md:inline">
                {user.name}
              </span>
              <div
                className="flex h-8 w-8 items-center justify-center rounded-full bg-wl-navy text-xs font-bold text-white"
                title={user.name}
                aria-hidden="true"
              >
                {initials}
              </div>
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 p-4 sm:p-6 lg:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
