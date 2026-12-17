import { useState } from 'react'
import { useAuth } from '../context/AuthContext'
import { DEMO_ACCOUNTS, MOCK_ACCESS_CODE } from '../constants/demoAccounts'
import { USE_MOCK } from '../services'
export default function Login() {
  const { login } = useAuth()
  const [id, setId] = useState(DEMO_ACCOUNTS[0].user_id)
  const [code, setCode] = useState('')
  const [error, setError] = useState('')
  const submit = (e) => { e.preventDefault(); setError(''); login(id, code.trim()).catch((err) => setError(err.message)) }
  const field = 'mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm'
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 p-4">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <h1 className="text-xl font-semibold text-sky-700">WarmLink</h1>
        <label className="block text-sm font-medium">Account
          <select value={id} onChange={(e) => setId(e.target.value)} className={field}>{DEMO_ACCOUNTS.map((a) => <option key={a.user_id} value={a.user_id}>{a.name}</option>)}</select>
        </label>
        <label className="block text-sm font-medium">Access code
          <input type="password" value={code} onChange={(e) => setCode(e.target.value)} className={field} />
        </label>
        {USE_MOCK && <p className="text-xs text-slate-500">Mock mode code: {MOCK_ACCESS_CODE}</p>}
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
        <button className="w-full rounded-lg bg-sky-600 py-2 text-sm font-medium text-white">Sign in</button>
      </form>
    </div>
  )
}
