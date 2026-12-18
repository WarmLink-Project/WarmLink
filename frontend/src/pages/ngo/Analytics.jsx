import { useCallback, useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../../services'

const LABEL = { BLANKETS: 'Blankets', WINTER_CLOTHES: 'Winter clothes', FOOD: 'Food' }
const STATUS_LABEL = (s) => s.replaceAll('_', ' ').toLowerCase().replace(/^./, (c) => c.toUpperCase())

function Stat({ label, value, hint }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4">
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-2 text-2xl font-bold text-slate-900">{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-400">{hint}</p>}
    </div>
  )
}

function ChartCard({ title, empty, children }) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-4">
      <h2 className="mb-3 font-semibold text-slate-900">{title}</h2>
      {empty ? <p className="py-10 text-center text-sm text-slate-500">No data yet.</p> : <div className="h-64">{children}</div>}
    </section>
  )
}

export default function Analytics() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [summary, resources] = await Promise.all([api.analytics.summary(), api.analytics.resources()])
      setData({ summary, resources: resources.resources })
    } catch (err) {
      setError(err.message || 'Could not load analytics')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  const s = data?.summary
  const byStatus = s ? Object.entries(s.requests.by_status).map(([k, v]) => ({ name: STATUS_LABEL(k), count: v })) : []
  const bySeverity = s ? ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'].map((k) => ({ name: STATUS_LABEL(k), count: s.requests.by_severity[k] || 0 })) : []
  const stock = (data?.resources || []).map((r) => ({ ...r, name: LABEL[r.resource_type] || r.resource_type }))

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Analytics</h1>
          <p className="mt-1 text-sm text-slate-500">How relief requests, stock and deliveries are progressing.</p>
        </div>
        <button onClick={load} disabled={loading} className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium hover:bg-slate-50 disabled:opacity-50">
          {loading ? 'Refreshing...' : 'Refresh'}
        </button>
      </div>

      {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      {!data && loading && <p className="py-10 text-center text-slate-500">Loading analytics...</p>}

      {s && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Total requests" value={s.requests.total} />
            <Stat label="People in requests" value={s.beneficiaries_total} />
            <Stat label="Deliveries" value={s.deliveries.total} hint={`${s.deliveries.by_status.DELIVERED || 0} delivered`} />
            <Stat label="Fulfilment rate" value={`${Math.round(s.fulfillment_rate * 100)}%`} hint="Delivered out of requested items" />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <ChartCard title="Requests by status" empty={!byStatus.length}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={byStatus}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="name" fontSize={11} interval={0} />
                  <YAxis allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="count" name="Requests" fill="#0284c7" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>

            <ChartCard title="Requests by severity" empty={!s.requests.total}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={bySeverity}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="name" fontSize={11} />
                  <YAxis allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="count" name="Requests" fill="#d97706" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>
          </div>

          <ChartCard title="Stock against need" empty={!stock.length}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={stock}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" fontSize={11} />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Legend />
                <Bar dataKey="available" name="In stock" fill="#16a34a" radius={[4, 4, 0, 0]} />
                <Bar dataKey="requested" name="Requested" fill="#0284c7" radius={[4, 4, 0, 0]} />
                <Bar dataKey="allocated" name="Allocated" fill="#7c3aed" radius={[4, 4, 0, 0]} />
                <Bar dataKey="delivered" name="Delivered" fill="#64748b" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </ChartCard>
        </>
      )}
    </div>
  )
}
