import { useCallback, useEffect, useMemo, useState } from 'react'
import { Activity, RefreshCw, Search } from 'lucide-react'
import { api } from '../../services'
import { AUDIT_ACTION } from '../../constants/enums'
import {
  Button,
  Card,
  EmptyState,
  ErrorAlert,
  LoadingState,
  PageHeader,
  StatCard,
} from '../../components'

function formatTimestamp(iso) {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export default function AuditLog() {
  const [events, setEvents] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [actionFilter, setActionFilter] = useState('ALL')

  const loadAudit = useCallback(async () => {
    const data = await api.audit.list()
    return data.items || []
  }, [])

  useEffect(() => {
    let active = true

    loadAudit()
      .then((items) => {
        if (!active) return
        setEvents(items)
        setError('')
      })
      .catch((err) => {
        if (!active) return
        setError(err.message || 'Unable to load audit log')
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [loadAudit])

  async function refresh() {
    setLoading(true)
    setError('')
    try {
      const items = await loadAudit()
      setEvents(items)
    } catch (err) {
      setError(err.message || 'Unable to load audit log')
    } finally {
      setLoading(false)
    }
  }

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()
    return events.filter((evt) => {
      const matchesSearch =
        !q ||
        evt.audit_id.toLowerCase().includes(q) ||
        evt.actor_id.toLowerCase().includes(q) ||
        evt.entity_id.toLowerCase().includes(q) ||
        evt.entity_type.toLowerCase().includes(q)
      const matchesAction =
        actionFilter === 'ALL' || evt.action === actionFilter
      return matchesSearch && matchesAction
    })
  }, [events, search, actionFilter])

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="NGO Command Centre"
        title="Audit Log"
        description="Chronological record of verifications, donations, allocations, and delivery updates."
        actions={
          <Button
            variant="outline"
            size="md"
            icon={RefreshCw}
            loading={loading}
            onClick={refresh}
          >
            Refresh
          </Button>
        }
      />

      <ErrorAlert message={error} onRetry={refresh} />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <StatCard
          label="Recorded Events"
          value={loading ? '—' : events.length}
          icon={Activity}
          tone="navy"
          loading={loading}
        />
      </div>

      <Card
        title="System Activity"
        subtitle={`${filtered.length} of ${events.length} events shown`}
        action={
          (search.trim() || actionFilter !== 'ALL') && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setSearch('')
                setActionFilter('ALL')
              }}
            >
              Clear filters
            </Button>
          )
        }
      >
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="relative">
            <Search
              className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-wl-text-subtle"
              aria-hidden="true"
            />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search actor ID, entity ID, audit ID..."
              aria-label="Search audit events"
              className="w-full rounded-xl border border-wl-border-strong bg-white py-2 pr-3 pl-9 text-sm text-wl-text focus:border-wl-navy focus:outline-none"
            />
          </div>

          <select
            value={actionFilter}
            onChange={(e) => setActionFilter(e.target.value)}
            aria-label="Filter by action"
            className="rounded-xl border border-wl-border-strong bg-white px-3.5 py-2 text-sm text-wl-text focus:border-wl-navy focus:outline-none"
          >
            <option value="ALL">All actions</option>
            {Object.values(AUDIT_ACTION).map((action) => (
              <option key={action} value={action}>
                {action.replaceAll('_', ' ')}
              </option>
            ))}
          </select>
        </div>

        <div className="mt-5">
          {loading ? (
            <LoadingState variant="table" count={5} label="Loading audit log..." />
          ) : filtered.length === 0 ? (
            <EmptyState
              compact
              icon={Activity}
              title="No audit events found"
              description="Actions performed in this session (approvals, allocations, deliveries) appear here."
            />
          ) : (
            <div className="overflow-x-auto rounded-xl border border-wl-border">
              <table className="w-full text-left text-sm">
                <thead className="bg-wl-bg-subtle text-xs font-semibold tracking-wider text-wl-text-muted uppercase">
                  <tr>
                    <th className="px-4 py-3">Audit ID</th>
                    <th className="px-4 py-3">Action</th>
                    <th className="px-4 py-3">Actor</th>
                    <th className="px-4 py-3">Entity</th>
                    <th className="px-4 py-3">Timestamp</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-wl-border bg-white">
                  {filtered.map((evt) => (
                    <tr
                      key={evt.audit_id}
                      className="transition-colors hover:bg-wl-bg/70"
                    >
                      <td className="px-4 py-3 font-semibold text-wl-navy whitespace-nowrap">
                        {evt.audit_id}
                      </td>
                      <td className="px-4 py-3 font-medium text-wl-text">
                        {evt.action.replaceAll('_', ' ')}
                      </td>
                      <td className="px-4 py-3 text-wl-text-muted whitespace-nowrap">
                        {evt.actor_id} ({evt.actor_role})
                      </td>
                      <td className="px-4 py-3 text-wl-text-muted whitespace-nowrap">
                        {evt.entity_type} · {evt.entity_id}
                      </td>
                      <td className="px-4 py-3 text-xs text-wl-text-subtle whitespace-nowrap">
                        {formatTimestamp(evt.created_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </Card>
    </div>
  )
}
