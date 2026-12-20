
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { ROLE } from '../constants/enums'
import { api } from '../services'
import CreateForm from './CreateForm'
import RequesterDashboard from './requester/RequesterDashboard'
import DonorDashboard from './donor/DonorDashboard'
import NgoDashboard from './ngo/NgoDashboard'

const items = (list) =>
  list
    .map((i) => `${i.quantity_requested ?? i.quantity} ${i.resource_type.replace('_', ' ').toLowerCase()}`)
    .join(', ')

const requestRow = (r) => [
  r.request_id,
  items(r.items),
  r.severity,
  r.status === 'PENDING_VERIFICATION' ? 'PENDING' : r.status,
]

const VIEWS = {
  REQUESTER: {
    title: 'My requests',
    load: () => api.requests.list(),
    head: ['ID', 'Items', 'Severity', 'Status'],
    row: requestRow,
  },
  NGO: {
    title: 'Relief requests',
    load: () => api.requests.list(),
    head: ['ID', 'Items', 'Severity', 'Status'],
    row: requestRow,
  },
  DONOR: {
    title: 'My donations',
    load: () => api.donations.list(),
    head: ['ID', 'Items', 'Status'],
    row: (d) => [d.donation_id, items(d.items), d.status],
  },
  VOLUNTEER: {
    title: 'My deliveries',
    load: () => api.deliveries.list(),
    head: ['ID', 'Items', 'Status'],
    row: (d) => [d.delivery_id, items(d.items), d.status],
  },
}

export default function Dashboard() {
  const { user } = useAuth()
  const role = user.role

  if (role === ROLE.REQUESTER) {
    return <RequesterDashboard />
  }

  if (role === ROLE.DONOR) {
    return <DonorDashboard />
  }

  if (role === ROLE.NGO) {
    return <NgoDashboard />
  }

  return <RoleDashboard user={user} />
}

function RoleDashboard({ user }) {
  const role = user.role
  const view = VIEWS[role]

  const [version, setVersion] = useState(0)
  const [rows, setRows] = useState(null)
  const [error, setError] = useState('')

  const reload = () => {
    setError('')
    setRows(null)
    setVersion((v) => v + 1)
  }

  useEffect(() => {
    let active = true

    view.load()
      .then((data) => {
        if (active) setRows(data.items || [])
      })
      .catch((err) => {
        if (active) setError(err.message || 'Unable to load data')
      })

    return () => {
      active = false
    }
  }, [view, version])

  async function decide(request, decision) {
    const reason =
      decision === 'REJECT'
        ? window.prompt('Reason for rejecting (3 or more characters)')
        : undefined

    if (reason === null) return

    try {
      await api.requests.verify(request.request_id, {
        decision,
        reason,
        version: request.version,
      })
      reload()
    } catch (err) {
      setError(err.message || 'Unable to update request')
    }
  }

  const pendingCount =
    rows?.filter((r) => r.status === 'PENDING_VERIFICATION').length ?? 0

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">
          {role === 'NGO' ? 'NGO Dashboard' : view.title}
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          Welcome, {user.name}. Here's your WarmLink overview.
        </p>
      </div>

      {role === 'NGO' && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-5">
              <p className="text-sm font-medium text-amber-800">
                Pending verification
              </p>
              <p className="mt-2 text-3xl font-bold text-amber-900">
                {rows ? pendingCount : '—'}
              </p>
              <p className="mt-1 text-xs text-amber-700">
                Requests waiting for review
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <p className="text-sm font-medium text-slate-600">
                Total relief requests
              </p>
              <p className="mt-2 text-3xl font-bold text-slate-900">
                {rows ? rows.length : '—'}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Requests visible to your NGO
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <p className="text-sm font-medium text-slate-600">
                NGO workspace
              </p>
              <p className="mt-2 text-lg font-semibold text-sky-700">
                Management
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Manage requests and resources
              </p>
            </div>
          </div>

          <div>
            <h2 className="mb-3 text-lg font-semibold text-slate-900">
              Quick actions
            </h2>

            <div className="grid gap-4 sm:grid-cols-2">
              <Link
                to="/inventory"
                className="rounded-xl border border-slate-200 bg-white p-5 transition hover:border-sky-400 hover:shadow-sm"
              >
                <span className="text-2xl">📦</span>
                <h3 className="mt-2 font-semibold text-slate-900">
                  Manage Inventory
                </h3>
                <p className="mt-1 text-sm text-slate-500">
                  Check available blankets, winter clothes and food.
                </p>
                <span className="mt-3 inline-block text-sm font-medium text-sky-700">
                  Open inventory →
                </span>
              </Link>

              <Link
                to="/allocation"
                className="rounded-xl border border-slate-200 bg-white p-5 transition hover:border-sky-400 hover:shadow-sm"
              >
                <span className="text-2xl">🚚</span>
                <h3 className="mt-2 font-semibold text-slate-900">
                  Manage Allocations
                </h3>
                <p className="mt-1 text-sm text-slate-500">
                  Simulate and commit resource distribution.
                </p>
                <span className="mt-3 inline-block text-sm font-medium text-sky-700">
                  Open allocation →
                </span>
              </Link>
            </div>
          </div>
        </>
      )}

      {(role === 'REQUESTER' || role === 'DONOR') && (
        <CreateForm role={role} onDone={reload} />
      )}

      <div>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-semibold text-slate-900">
            {view.title}
          </h2>

          <button
            onClick={reload}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Refresh
          </button>
        </div>

        {error && (
          <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
            {error}
          </p>
        )}

        {!error && !rows && (
          <p className="text-sm text-slate-500">Loading...</p>
        )}

        {rows?.length === 0 && (
          <p className="rounded-lg border border-slate-200 bg-white p-5 text-sm text-slate-500">
            Nothing here yet.
          </p>
        )}

        {rows?.length > 0 && (
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-100">
                <tr>
                  {view.head.map((heading) => (
                    <th key={heading} className="px-3 py-3">
                      {heading}
                    </th>
                  ))}
                  {role === 'NGO' && (
                    <th className="px-3 py-3">Action</th>
                  )}
                </tr>
              </thead>

              <tbody>
                {rows.map((request) => {
                  const cells = view.row(request)

                  return (
                    <tr
                      key={cells[0]}
                      className="border-t border-slate-100"
                    >
                      {cells.map((cell, index) => (
                        <td
                          key={index}
                          className="px-3 py-3"
                        >
                          {cell}
                        </td>
                      ))}

                      {role === 'NGO' && (
                        <td className="whitespace-nowrap px-3 py-3">
                          {request.status === 'PENDING_VERIFICATION' ? (
                            <>
                              <button
                                onClick={() => decide(request, 'APPROVE')}
                                className="mr-2 rounded bg-green-600 px-3 py-1.5 text-white hover:bg-green-700"
                              >
                                Approve
                              </button>

                              <button
                                onClick={() => decide(request, 'REJECT')}
                                className="rounded bg-red-600 px-3 py-1.5 text-white hover:bg-red-700"
                              >
                                Reject
                              </button>
                            </>
                          ) : (
                            <span className="text-xs text-slate-400">
                              Reviewed
                            </span>
                          )}
                        </td>
                      )}
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
