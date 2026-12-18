import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { ArrowLeft, LogIn } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { DEMO_ACCOUNTS, MOCK_ACCESS_CODE } from '../constants/demoAccounts'
import { USE_MOCK } from '../services'
import { Button, Card, ErrorAlert, WarmLinkLogo } from '../components'

export default function Login() {
  const { login } = useAuth()
  const [searchParams] = useSearchParams()
  const requestedRole = searchParams.get('role')

  const initialAccount =
    DEMO_ACCOUNTS.find((a) => a.role === requestedRole)?.user_id ??
    DEMO_ACCOUNTS[0].user_id

  const [id, setId] = useState(initialAccount)
  const [code, setCode] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = (e) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    login(id, code.trim())
      .catch((err) => setError(err.message || 'Sign in failed'))
      .finally(() => setBusy(false))
  }

  const field =
    'mt-1.5 w-full rounded-xl border border-wl-border-strong bg-white px-3.5 py-2.5 text-sm text-wl-text focus:border-wl-navy focus:outline-none'

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-wl-bg p-4">
      <div className="w-full max-w-md space-y-4">
        <Link
          to="/"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-wl-text-muted transition-colors hover:text-wl-navy"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to home
        </Link>

        <Card padding="lg">
          <div className="mb-6">
            <WarmLinkLogo size="md" />
            <h1 className="mt-4 text-2xl font-bold text-wl-navy">
              Sign in to WarmLink
            </h1>
            <p className="mt-1 text-sm text-wl-text-muted">
              Select a demo account and enter the access code to continue.
            </p>
          </div>

          <form onSubmit={submit} className="space-y-4">
            <label className="block text-sm font-medium text-wl-navy">
              Account
              <select
                value={id}
                onChange={(e) => setId(e.target.value)}
                className={field}
              >
                {DEMO_ACCOUNTS.map((a) => (
                  <option key={a.user_id} value={a.user_id}>
                    {a.name} ({a.role})
                  </option>
                ))}
              </select>
            </label>

            <label className="block text-sm font-medium text-wl-navy">
              Access code
              <input
                type="password"
                value={code}
                onChange={(e) => setCode(e.target.value)}
                placeholder="Enter access code"
                required
                className={field}
              />
            </label>

            {USE_MOCK && (
              <p className="rounded-lg bg-wl-bg-subtle px-3 py-2 text-xs text-wl-text-muted">
                Mock mode access code:{' '}
                <strong className="font-semibold text-wl-navy">
                  {MOCK_ACCESS_CODE}
                </strong>
              </p>
            )}

            <ErrorAlert message={error} onDismiss={() => setError('')} />

            <Button
              type="submit"
              variant="accent"
              size="lg"
              fullWidth
              loading={busy}
              icon={LogIn}
            >
              Sign in
            </Button>
          </form>
        </Card>
      </div>
    </div>
  )
}
