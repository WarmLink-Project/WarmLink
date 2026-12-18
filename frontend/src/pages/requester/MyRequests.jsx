import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  CheckCircle2,
  ClipboardList,
  Clock,
  Eye,
  Plus,
  RefreshCw,
  Search,
  Truck,
} from 'lucide-react'
import { api } from '../../services'
import { REQUEST_STATUS, RESOURCE_TYPE } from '../../constants/enums'
import RequestDetailsModal from './RequestDetailsModal'
import {
  Button,
  Card,
  EmptyState,
  ErrorAlert,
  LoadingState,
  PageHeader,
  SeverityBadge,
  StatCard,
  StatusBadge,
} from '../../components'

const RESOURCE_LABELS = {
  [RESOURCE_TYPE.BLANKETS]: 'Blankets',
  [RESOURCE_TYPE.WINTER_CLOTHES]: 'Winter Clothes',
  [RESOURCE_TYPE.FOOD]: 'Food',
}

const STATUS_OPTIONS = [
  { value: 'ALL', label: 'All statuses' },
  { value: REQUEST_STATUS.PENDING_VERIFICATION, label: 'Pending verification' },
  { value: REQUEST_STATUS.APPROVED, label: 'Approved' },
  { value: REQUEST_STATUS.ALLOCATED, label: 'Allocated' },
  { value: REQUEST_STATUS.PARTIALLY_FULFILLED, label: 'Partially fulfilled' },
  { value: REQUEST_STATUS.FULFILLED, label: 'Fulfilled' },
  { value: REQUEST_STATUS.REJECTED, label: 'Rejected' },
]

function formatItems(list = []) {
  return list
    .map(
      (i) =>
        `${i.quantity_requested ?? i.quantity} ${
          RESOURCE_LABELS[i.resource_type] ||
          i.resource_type.replaceAll('_', ' ').toLowerCase()
        }`,
    )
    .join(', ')
}

function formatDate(iso) {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

export default function MyRequests() {
  const [requests, setRequests] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('ALL')
  const [sortOrder, setSortOrder] = useState('NEWEST')

  const [selectedRequest, setSelectedRequest] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState('')

  const loadRequests = useCallback(async () => {
    const data = await api.requests.list()
    return data.items || []
  }, [])

  useEffect(() => {
    let active = true

    loadRequests()
      .then((items) => {
        if (!active) return
        setRequests(items)
        setError('')
      })
      .catch((err) => {
        if (!active) return
        setError(err.message || 'Unable to load your requests')
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [loadRequests])

  async function refresh() {
    setLoading(true)
    setError('')
    try {
      const items = await loadRequests()
      setRequests(items)
    } catch (err) {
      setError(err.message || 'Unable to load your requests')
    } finally {
      setLoading(false)
    }
  }

  async function openDetails(req) {
    setSelectedRequest(req)
    setDetailError('')
    setDetailLoading(true)
    try {
      const fresh = await api.requests.get(req.request_id)
      setSelectedRequest(fresh)
    } catch (err) {
      setDetailError(err.message || 'Could not load full request details')
    } finally {
      setDetailLoading(false)
    }
  }

  const stats = useMemo(() => {
    const pending = requests.filter(
      (r) => r.status === REQUEST_STATUS.PENDING_VERIFICATION,
    ).length
    const inProgress = requests.filter((r) =>
      [
        REQUEST_STATUS.APPROVED,
        REQUEST_STATUS.ALLOCATED,
        REQUEST_STATUS.PARTIALLY_FULFILLED,
      ].includes(r.status),
    ).length
    const completed = requests.filter((r) =>
      [REQUEST_STATUS.FULFILLED, REQUEST_STATUS.COMPLETED].includes(r.status),
    ).length

    return { total: requests.length, pending, inProgress, completed }
  }, [requests])

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()

    const list = requests.filter((r) => {
      const matchesSearch =
        !q ||
        r.request_id.toLowerCase().includes(q) ||
        (r.description || '').toLowerCase().includes(q) ||
        (r.location?.area_label || '').toLowerCase().includes(q)

      const matchesStatus =
        statusFilter === 'ALL' || r.status === statusFilter

      return matchesSearch && matchesStatus
    })

    return list.sort((a, b) => {
      const diff = new Date(b.created_at) - new Date(a.created_at)
      return sortOrder === 'NEWEST' ? diff : -diff
    })
  }, [requests, search, statusFilter, sortOrder])

  const hasFilters = Boolean(search.trim()) || statusFilter !== 'ALL'

  function clearFilters() {
    setSearch('')
    setStatusFilter('ALL')
  }

  const selectClass =
    'rounded-xl border border-wl-border-strong bg-white px-3.5 py-2 text-sm text-wl-text focus:border-wl-navy focus:outline-none'

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Requester Workspace"
        title="My Requests"
        description="Search, filter, and inspect every winter-relief request submitted from your account."
        actions={
          <>
            <Button
              variant="outline"
              size="md"
              icon={RefreshCw}
              loading={loading}
              onClick={refresh}
            >
              Refresh
            </Button>
            <Link to="/requests/new">
              <Button variant="accent" size="md" icon={Plus}>
                Create Request
              </Button>
            </Link>
          </>
        }
      />

      <ErrorAlert message={error} onRetry={refresh} />

      {/* A. Summary cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Total Requests"
          value={loading ? '—' : stats.total}
          icon={ClipboardList}
          tone="navy"
          loading={loading}
        />
        <StatCard
          label="Pending"
          value={loading ? '—' : stats.pending}
          icon={Clock}
          tone="warning"
          loading={loading}
        />
        <StatCard
          label="Approved / In Progress"
          value={loading ? '—' : stats.inProgress}
          icon={Truck}
          tone="orange"
          loading={loading}
        />
        <StatCard
          label="Completed"
          value={loading ? '—' : stats.completed}
          icon={CheckCircle2}
          tone="success"
          loading={loading}
        />
      </div>

      {/* B. Search and Filters + C. Requests List */}
      <Card
        title="Submitted Requests"
        subtitle={`${filtered.length} of ${requests.length} requests shown`}
        action={
          hasFilters && (
            <Button variant="ghost" size="sm" onClick={clearFilters}>
              Clear filters
            </Button>
          )
        }
      >
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="relative sm:col-span-2">
            <Search
              className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-wl-text-subtle"
              aria-hidden="true"
            />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by request ID, description, or area..."
              aria-label="Search requests"
              className="w-full rounded-xl border border-wl-border-strong bg-white py-2 pr-3 pl-9 text-sm text-wl-text focus:border-wl-navy focus:outline-none"
            />
          </div>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter by request status"
            className={selectClass}
          >
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>

          <select
            value={sortOrder}
            onChange={(e) => setSortOrder(e.target.value)}
            aria-label="Sort by submission date"
            className={selectClass}
          >
            <option value="NEWEST">Newest first</option>
            <option value="OLDEST">Oldest first</option>
          </select>
        </div>

        <div className="mt-5">
          {loading ? (
            <LoadingState
              variant="table"
              count={5}
              label="Loading your requests..."
            />
          ) : filtered.length === 0 ? (
            <EmptyState
              compact
              icon={ClipboardList}
              title={
                hasFilters
                  ? 'No matching requests found'
                  : 'No requests submitted yet'
              }
              description={
                hasFilters
                  ? 'Try adjusting your search query or status filter.'
                  : 'Submit your first winter-relief request to track it here.'
              }
              action={
                hasFilters ? (
                  <Button variant="outline" size="sm" onClick={clearFilters}>
                    Reset filters
                  </Button>
                ) : (
                  <Link to="/requests/new">
                    <Button variant="accent" size="sm" icon={Plus}>
                      Request Winter Essentials
                    </Button>
                  </Link>
                )
              }
            />
          ) : (
            <div className="overflow-x-auto rounded-xl border border-wl-border">
              <table className="w-full text-left text-sm">
                <thead className="bg-wl-bg-subtle text-xs font-semibold tracking-wider text-wl-text-muted uppercase">
                  <tr>
                    <th className="px-4 py-3">Request ID</th>
                    <th className="px-4 py-3">Description & Essentials</th>
                    <th className="px-4 py-3">Submitted</th>
                    <th className="px-4 py-3">Severity</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>

                <tbody className="divide-y divide-wl-border bg-white">
                  {filtered.map((req) => (
                    <tr
                      key={req.request_id}
                      className="transition-colors hover:bg-wl-bg/70"
                    >
                      <td className="px-4 py-3.5 font-semibold text-wl-navy whitespace-nowrap">
                        {req.request_id}
                      </td>
                      <td className="max-w-md px-4 py-3.5">
                        <p className="truncate font-medium text-wl-text">
                          {req.description}
                        </p>
                        <p className="mt-0.5 text-xs text-wl-text-subtle">
                          {formatItems(req.items)}
                        </p>
                      </td>
                      <td className="px-4 py-3.5 text-xs text-wl-text-muted whitespace-nowrap">
                        {formatDate(req.created_at)}
                      </td>
                      <td className="px-4 py-3.5">
                        <SeverityBadge severity={req.severity} />
                      </td>
                      <td className="px-4 py-3.5">
                        <StatusBadge status={req.status} />
                      </td>
                      <td className="px-4 py-3.5 text-right">
                        <Button
                          variant="ghost"
                          size="sm"
                          icon={Eye}
                          onClick={() => openDetails(req)}
                        >
                          View Details
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </Card>

      <RequestDetailsModal
        request={selectedRequest}
        loading={detailLoading}
        error={detailError}
        onClose={() => setSelectedRequest(null)}
      />
    </div>
  )
}
