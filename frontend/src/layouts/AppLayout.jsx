
import { NavLink, Outlet } from 'react-router-dom'
import { LogOut } from 'lucide-react'
import { useAuth } from '../context/AuthContext'

export default function AppLayout() {
  const { user, logout } = useAuth()

  const showInventory = ['NGO', 'DONOR'].includes(user.role)
  const showAllocation = user.role === 'NGO'
  const showDeliveries = user.role === 'VOLUNTEER'
  const showDeliveryManagement = user.role === 'NGO'

  const linkClass = ({ isActive }) =>
    isActive
      ? 'font-semibold text-sky-700'
      : 'text-slate-600 hover:text-sky-700'

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-3">
        <div className="flex items-center gap-6">
          <span className="font-semibold text-sky-700">WarmLink</span>

          <nav className="flex flex-wrap items-center gap-3 text-sm">
            <NavLink to="/" end className={linkClass}>
              Dashboard
            </NavLink>

            {showInventory && (
              <NavLink to="/inventory" className={linkClass}>
                Inventory
              </NavLink>
            )}

            {showAllocation && (
              <NavLink to="/allocation" className={linkClass}>
                Allocation
              </NavLink>
            )}

            {showDeliveryManagement && (
              <NavLink to="/delivery-management" className={linkClass}>
                Delivery Management
              </NavLink>
            )}

            {showDeliveryManagement && (
              <NavLink to="/analytics" className={linkClass}>
                Analytics
              </NavLink>
            )}

            {['NGO', 'VOLUNTEER'].includes(user.role) && (
              <NavLink to="/map" className={linkClass}>
                Map
              </NavLink>
            )}

            {showDeliveries && (
              <NavLink to="/deliveries" className={linkClass}>
                Deliveries
              </NavLink>
            )}
          </nav>
        </div>

        <div className="flex min-w-0 items-center gap-3">
          <span className="truncate text-sm text-slate-600">
            {user.name}
          </span>

          <button
            onClick={logout}
            className="flex shrink-0 items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-sm"
          >
            <LogOut size={16} />
            Logout
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-6xl p-4 sm:p-6">
        <Outlet />
      </main>
    </div>
  )
}
