import { useEffect, useState } from 'react'
import { useAuth } from '../context/AuthContext'
import { api } from '../services'
import CreateForm from './CreateForm'
const items = (list) => list.map((i) => `${i.quantity_requested ?? i.quantity} ${i.resource_type.replace('_', ' ').toLowerCase()}`).join(', ')
const requestRow = (r) => [r.request_id, items(r.items), r.severity, r.status === 'PENDING_VERIFICATION' ? 'PENDING' : r.status]
const VIEWS = {
  REQUESTER: { title: 'My requests', load: () => api.requests.list(), head: ['ID', 'Items', 'Severity', 'Status'], row: requestRow },
  NGO: { title: 'Relief requests', load: () => api.requests.list(), head: ['ID', 'Items', 'Severity', 'Status'], row: requestRow },
  DONOR: { title: 'My donations', load: () => api.donations.list(), head: ['ID', 'Items', 'Status'], row: (d) => [d.donation_id, items(d.items), d.status] },
  VOLUNTEER: { title: 'My deliveries', load: () => api.deliveries.list(), head: ['ID', 'Items', 'Status'], row: (d) => [d.delivery_id, items(d.items), d.status] },
}
export default function Dashboard() {
  const { role } = useAuth().user
  const view = VIEWS[role]
  const [version, setVersion] = useState(0)
  const reload = () => { setError(''); setVersion((v) => v + 1) }
  const [rows, setRows] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => { view.load().then((d) => setRows(d.items)).catch((e) => setError(e.message)) }, [view, version])

  async function decide(r, decision) {
    const reason = decision === 'REJECT' ? window.prompt('Reason for rejecting (3 or more characters)') : undefined
    if (reason === null) return
    try {
      await api.requests.verify(r.request_id, { decision, reason, version: r.version })
      reload()
    } catch (e) { setError(e.message) }
  }
  return (
    <>
      <h1 className="mb-4 text-2xl font-semibold text-slate-900">{view.title}</h1>
      {(role === 'REQUESTER' || role === 'DONOR') && <CreateForm role={role} onDone={reload} />}
      {error && <p className="text-red-700">{error}</p>}
      {!error && !rows && <p className="text-slate-500">Loading…</p>}
      {rows?.length === 0 && <p className="text-slate-500">Nothing here yet.</p>}
      {rows?.length > 0 && (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-100"><tr>{view.head.map((h) => <th key={h} className="px-3 py-2">{h}</th>)}{role === 'NGO' && <th className="px-3 py-2">Action</th>}</tr></thead>
            <tbody>{rows.map((r) => {
              const cells = view.row(r)
              return (
                <tr key={cells[0]} className="border-t border-slate-100">
                  {cells.map((c, i) => <td key={i} className={i ? 'px-3 py-2' : 'whitespace-nowrap px-3 py-2'}>{c}</td>)}
                  {role === 'NGO' && (
                    <td className="whitespace-nowrap px-3 py-2">
                      {r.status === 'PENDING_VERIFICATION' && (
                        <>
                          <button onClick={() => decide(r, 'APPROVE')} className="mr-2 rounded bg-green-600 px-2 py-1 text-white">Approve</button>
                          <button onClick={() => decide(r, 'REJECT')} className="rounded bg-red-600 px-2 py-1 text-white">Reject</button>
                        </>
                      )}
                    </td>
                  )}
                </tr>
              )
            })}</tbody>
          </table>
        </div>
      )}
    </>
  )
}
