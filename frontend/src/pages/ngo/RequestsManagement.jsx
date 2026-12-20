import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  CheckCircle2,
  ClipboardList,
  Clock,
  Eye,
  MapPin,
  RefreshCw,
  Search,
  ShieldCheck,
  XCircle,
} from 'lucide-react'
import { api } from '../../services'
import {
  REQUEST_STATUS,
  RESOURCE_TYPE,
  SEVERITY,
  VERIFICATION_DECISION,
} from '../../constants/enums'
import {
  Button,
  Card,
  EmptyState,
  ErrorAlert,
  LoadingState,
  Modal,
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

export default function RequestsManagement() {
  const [requests, setRequests] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState('')

  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('ALL')
  const [severityFilter, setSeverityFilter] = useState('ALL')

  const [selected, setSelected] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState('')
  const [overrideSeverity, setOverrideSeverity] = useState('')
  const [rejectMode, setRejectMode] = useState(false)
  const [rejectReason, setRejectReason] = useState('')
  const [verifying, setVerifying] = useState(false)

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
        setError(err.message || 'Unable to load requests')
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
      setError(err.message || 'Unable to load requests')
    } finally {
      setLoading(false)
    }
  }

  async function openReview(req) {
    setSelected(req)
    setOverrideSeverity(req.severity)
    setRejectMode(false)
    setRejectReason('')
    setDetailError('')
    setDetailLoading(true)
    try {
      const fresh = await api.requests.get(req.request_id)
      setSelected(fresh)
      setOverrideSeverity(fresh.severity)
    } catch (err) {
      setDetailError(err.message || 'Could not load full request details')
    } finally {
      setDetailLoading(false)
    }
  }

  async function handleVerify(decision) {
    if (!selected) return

    if (
      decision === VERIFICATION_DECISION.REJECT &&
      rejectReason.trim().length < 3
    ) {
      setDetailError('Please enter a rejection reason of at least 3 characters.')
      return
    }

    setVerifying(true)
    setDetailError('')
    setFeedback('')

    try {
      await api.requests.verify(selected.request_id, {
        decision,
        reason:
          decision === VERIFICATION_DECISION.REJECT
            ? rejectReason.trim()
            : undefined,
        severity: overrideSeverity || selected.severity,
        version: selected.version,
      })

      setFeedback(
        `Request ${selected.request_id} ${
          decision === VERIFICATION_DECISION.APPROVE ? 'approved' : 'rejected'
        }.`,
      )
      setSelected(null)
      await refresh()
    } catch (err) {
      setDetailError(err.message || 'Verification failed')
    } finally {
      setVerifying(false)
    }
  }

  const stats = useMemo(() => {
    const pending = requests.filter(
      (r) => r.status === REQUEST_STATUS.PENDING_VERIFICATION,
    ).length
    const approved = requests.filter((r) =>
      [
        REQUEST_STATUS.APPROVED,
        REQUEST_STATUS.ALLOCATED,
        REQUEST_STATUS.PARTIALLY_FULFILLED,
        REQUEST_STATUS.FULFILLED,
      ].includes(r.status),
    ).length
    const rejected = requests.filter(
      (r) => r.status === REQUEST_STATUS.REJECTED,
    ).length
    return { total: requests.length, pending, approved, rejected }
  }, [requests])

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()
    return requests
      .filter((r) => {
        const matchesSearch =
          !q ||
          r.request_id.toLowerCase().includes(q) ||
          (r.description || '').toLowerCase().includes(q) ||
          (r.location?.area_label || '').toLowerCase().includes(q) ||
          (r.location?.address || '').toLowerCase().includes(q)

        const matchesStatus =
          statusFilter === 'ALL' || r.status === statusFilter
        const matchesSeverity =
          severityFilter === 'ALL' || r.severity === severityFilter

        return matchesSearch && matchesStatus && matchesSeverity
      })
      .sort((a, b) => new Date(b.created_at) - new Date(a.created_at))
  }, [requests, search, statusFilter, severityFilter])

  const hasFilters =
    Boolean(search.trim()) ||
    statusFilter !== 'ALL' ||
    severityFilter !== 'ALL'

  const selectClass =
    'rounded-xl border border-wl-border-strong bg-white px-3.5 py-2 text-sm text-wl-text focus:border-wl-navy focus:outline-none'

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="NGO Command Centre"
        title="Requests Management"
        description="Review incoming relief requests, inspect evidence, and approve or reject needs before allocation."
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

      {feedback && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-xl border border-wl-success-border bg-wl-success-bg px-4 py-3 text-sm font-medium text-wl-success"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{feedback}</span>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Total Requests"
          value={loading ? '—' : stats.total}
          icon={ClipboardList}
          tone="navy"
          loading={loading}
        />
        <StatCard
          label="Pending Review"
          value={loading ? '—' : stats.pending}
          icon={Clock}
          tone={stats.pending > 0 ? 'warning' : 'neutral'}
          loading={loading}
        />
        <StatCard
          label="Approved & Active"
          value={loading ? '—' : stats.approved}
          icon={ShieldCheck}
          tone="success"
          loading={loading}
        />
        <StatCard
          label="Rejected"
          value={loading ? '—' : stats.rejected}
          icon={XCircle}
          tone="neutral"
          loading={loading}
        />
      </div>

      <Card
        title="All Relief Requests"
        subtitle={`${filtered.length} of ${requests.length} requests shown`}
        action={
          hasFilters && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setSearch('')
                setStatusFilter('ALL')
                setSeverityFilter('ALL')
              }}
            >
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
              placeholder="Search request ID, area, description..."
              aria-label="Search requests"
              className="w-full rounded-xl border border-wl-border-strong bg-white py-2 pr-3 pl-9 text-sm text-wl-text focus:border-wl-navy focus:outline-none"
            />
          </div>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter by status"
            className={selectClass}
          >
            <option value="ALL">All statuses</option>
            {Object.values(REQUEST_STATUS).map((s) => (
              <option key={s} value={s}>
                {s.replaceAll('_', ' ')}
              </option>
            ))}
          </select>

          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            aria-label="Filter by severity"
            className={selectClass}
          >
            <option value="ALL">All severities</option>
            {Object.values(SEVERITY).map((sev) => (
              <option key={sev} value={sev}>
                {sev}
              </option>
            ))}
          </select>
        </div>

        <div className="mt-5">
          {loading ? (
            <LoadingState variant="table" count={5} label="Loading requests..." />
          ) : filtered.length === 0 ? (
            <EmptyState
              compact
              icon={ClipboardList}
              title="No matching requests"
              description="Adjust your search or filter selections."
            />
          ) : (
            <div className="overflow-x-auto rounded-xl border border-wl-border">
              <table className="w-full text-left text-sm">
                <thead className="bg-wl-bg-subtle text-xs font-semibold tracking-wider text-wl-text-muted uppercase">
                  <tr>
                    <th className="px-4 py-3">Request</th>
                    <th className="px-4 py-3">Location & People</th>
                    <th className="px-4 py-3">Essentials</th>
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
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        <p className="font-semibold text-wl-navy">
                          {req.request_id}
                        </p>
                        <p className="text-xs text-wl-text-subtle">
                          {formatDate(req.created_at)}
                        </p>
                      </td>
                      <td className="px-4 py-3.5">
                        <p className="inline-flex items-center gap-1 font-medium text-wl-text">
                          <MapPin
                            className="h-3.5 w-3.5 text-wl-orange"
                            aria-hidden="true"
                          />
                          {req.location?.area_label || 'Delhi'}
                        </p>
                        <p className="text-xs text-wl-text-subtle">
                          {req.beneficiaries} people
                        </p>
                      </td>
                      <td className="px-4 py-3.5 text-wl-text">
                        {formatItems(req.items)}
                      </td>
                      <td className="px-4 py-3.5">
                        <SeverityBadge severity={req.severity} />
                      </td>
                      <td className="px-4 py-3.5">
                        <StatusBadge status={req.status} />
                      </td>
                      <td className="px-4 py-3.5 text-right whitespace-nowrap">
                        <Button
                          variant={
                            req.status === REQUEST_STATUS.PENDING_VERIFICATION
                              ? 'accent'
                              : 'ghost'
                          }
                          size="sm"
                          icon={Eye}
                          onClick={() => openReview(req)}
                        >
                          {req.status === REQUEST_STATUS.PENDING_VERIFICATION
                            ? 'Review'
                            : 'Details'}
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

      {/* Request Verification & Details Modal */}
      <Modal
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        size="lg"
        title={selected ? `Request ${selected.request_id}` : 'Request Details'}
        description={
          selected
            ? `Submitted ${formatDate(selected.created_at)} · Requester ${selected.requester_id}`
            : ''
        }
        footer={
          selected?.status === REQUEST_STATUS.PENDING_VERIFICATION ? (
            <>
              <Button
                variant="outline"
                disabled={verifying}
                onClick={() => setSelected(null)}
              >
                Cancel
              </Button>
              {!rejectMode ? (
                <>
                  <Button
                    variant="danger"
                    disabled={verifying || detailLoading}
                    onClick={() => {
                      setDetailError('')
                      setRejectMode(true)
                    }}
                  >
                    Reject
                  </Button>
                  <Button
                    variant="accent"
                    loading={verifying}
                    disabled={detailLoading}
                    onClick={() => handleVerify(VERIFICATION_DECISION.APPROVE)}
                  >
                    Approve Request
                  </Button>
                </>
              ) : (
                <>
                  <Button
                    variant="ghost"
                    disabled={verifying}
                    onClick={() => setRejectMode(false)}
                  >
                    Back
                  </Button>
                  <Button
                    variant="danger"
                    loading={verifying}
                    onClick={() => handleVerify(VERIFICATION_DECISION.REJECT)}
                  >
                    Confirm Rejection
                  </Button>
                </>
              )}
            </>
          ) : (
            <Button variant="outline" onClick={() => setSelected(null)}>
              Close
            </Button>
          )
        }
      >
        {detailLoading ? (
          <LoadingState label="Loading request details..." />
        ) : (
          <div className="space-y-4 text-sm">
            <ErrorAlert message={detailError} />

            {selected && (
              <>
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={selected.status} />
                  <SeverityBadge severity={selected.severity} />
                  <span className="text-xs text-wl-text-muted">
                    {selected.beneficiaries} beneficiaries
                  </span>
                </div>

                <div className="rounded-xl border border-wl-border bg-wl-bg-subtle/60 p-4">
                  <p className="text-xs font-semibold text-wl-text-subtle uppercase">
                    Description & Location
                  </p>
                  <p className="mt-1 text-wl-text">{selected.description}</p>
                  <p className="mt-2 inline-flex items-center gap-1.5 text-xs text-wl-text-muted">
                    <MapPin
                      className="h-3.5 w-3.5 text-wl-orange"
                      aria-hidden="true"
                    />
                    {selected.location?.address ||
                      selected.location?.area_label ||
                      'Location unavailable'}
                  </p>
                </div>

                <div className="divide-y divide-wl-border rounded-xl border border-wl-border">
                  {(selected.items || []).map((item) => (
                    <div
                      key={item.resource_type}
                      className="flex items-center justify-between px-4 py-2.5"
                    >
                      <span className="font-medium text-wl-navy">
                        {RESOURCE_LABELS[item.resource_type] ||
                          item.resource_type}
                      </span>
                      <span className="text-xs text-wl-text-muted">
                        Requested: <strong>{item.quantity_requested}</strong> ·
                        Allocated: <strong>{item.quantity_allocated ?? 0}</strong>{' '}
                        · Delivered:{' '}
                        <strong>{item.quantity_delivered ?? 0}</strong>
                      </span>
                    </div>
                  ))}
                </div>

                {selected.image_urls?.length > 0 && (
                  <div>
                    <p className="mb-2 text-xs font-semibold text-wl-text-subtle uppercase">
                      Supporting Evidence
                    </p>
                    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                      {selected.image_urls.map((url, idx) => (
                        <img
                          key={idx}
                          src={url}
                          alt={`Evidence ${idx + 1}`}
                          className="h-28 w-full rounded-xl border border-wl-border object-cover"
                        />
                      ))}
                    </div>
                  </div>
                )}

                {selected.status === REQUEST_STATUS.PENDING_VERIFICATION && (
                  <div className="space-y-3 rounded-xl border border-wl-border bg-white p-4">
                    <label className="block text-xs font-semibold text-wl-navy uppercase">
                      Severity Assessment
                      <select
                        value={overrideSeverity}
                        onChange={(e) => setOverrideSeverity(e.target.value)}
                        className="mt-1.5 w-full rounded-xl border border-wl-border-strong bg-white px-3 py-2 text-sm font-normal text-wl-text focus:border-wl-navy focus:outline-none"
                      >
                        {Object.values(SEVERITY).map((sev) => (
                          <option key={sev} value={sev}>
                            {sev}
                          </option>
                        ))}
                      </select>
                    </label>

                    {rejectMode && (
                      <label className="block text-xs font-semibold text-red-900 uppercase">
                        Rejection Reason (required, 3+ characters)
                        <textarea
                          rows={2}
                          value={rejectReason}
                          onChange={(e) => setRejectReason(e.target.value)}
                          placeholder="Explain why this request is being rejected..."
                          className="mt-1.5 w-full rounded-xl border border-red-300 bg-white px-3 py-2 text-sm font-normal text-wl-text focus:border-red-600 focus:outline-none"
                        />
                      </label>
                    )}
                  </div>
                )}

                {selected.verification && (
                  <div className="rounded-xl border border-wl-border bg-wl-bg-subtle/60 p-3 text-xs text-wl-text-muted">
                    <strong>{selected.verification.decision}</strong> by{' '}
                    {selected.verification.verified_by}
                    {selected.verification.reason
                      ? ` — ${selected.verification.reason}`
                      : ''}
                  </div>
                )}
              </>
            )}
          </div>
        )}
      </Modal>
    </div>
  )
}
