import { Outlet } from 'react-router-dom'
import { LogOut } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
export default function AppLayout() {
  const { user, logout } = useAuth()
  return (
    <div className="min-h-screen bg-slate-50">
      <header className="flex items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-3">
        <span className="font-semibold text-sky-700">WarmLink</span>
        <div className="flex min-w-0 items-center gap-3">
          <span className="truncate text-sm text-slate-600">{user.name}</span>
          <button onClick={logout} className="flex shrink-0 items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-sm"><LogOut size={16} />Logout</button>
        </div>
      </header>
      <main className="mx-auto max-w-6xl p-4 sm:p-6"><Outlet /></main>
    </div>
  )
}
