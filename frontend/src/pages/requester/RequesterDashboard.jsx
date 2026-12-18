import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  Calendar,
  CheckCircle2,
  ClipboardList,
  Clock,
  Eye,
  HandHeart,
  Info,
  MapPin,
  Package,
  Plus,
  RefreshCw,
  ShieldCheck,
  Truck,
  Users,
} from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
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

const PROGRESS_STEPS = [
  { key: REQUEST_STATUS.PENDING_VERIFICATION, label: 'Submitted' },
  { key: REQUEST_STATUS.APPROVED, label: 'Verified' },
  { key: REQUEST_STATUS.ALLOCATED, label: 'Allocated' },
  { key: REQUEST_STATUS.FULFILLED, label: 'Delivered' },
]

function formatItemsSummary(list = []) {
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

function getProgressIndex(status) {
  if (
    status === REQUEST_STATUS.FULFILLED ||
    status === REQUEST_STATUS.COMPLETED
  ) {
    return 3
  }
  if (
    status === REQUEST_STATUS.ALLOCATED ||
    status === REQUEST_STATUS.PARTIALLY_FULFILLED
  ) {
    return 2
  }
  if (status === REQUEST_STATUS.APPROVED) {
    return 1
  }
  return 0
}

export default function RequesterDashboard() {
  const { user } = useAuth()
  const [requests, setRequests] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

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

  async function openRequestDetails(req) {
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

    return {
      total: requests.length,
      pending,
      inProgress,
      completed,
    }
  }, [requests])

  const activeRequest = useMemo(() => {
    if (!requests.length) return null
    const sorted = [...requests].sort(
      (a, b) => new Date(b.created_at) - new Date(a.created_at),
    )
    return (
      sorted.find((r) =>
        [
          REQUEST_STATUS.ALLOCATED,
          REQUEST_STATUS.PARTIALLY_FULFILLED,
          REQUEST_STATUS.APPROVED,
          REQUEST_STATUS.PENDING_VERIFICATION,
        ].includes(r.status),
      ) || sorted[0]
    )
  }, [requests])

  const recentPreview = useMemo(
    () =>
      [...requests]
        .sort((a, b) => new Date(b.created_at) - new Date(a.created_at))
        .slice(0, 3),
    [requests],
  )

  return (
    <div className="space-y-6">
      {/* A. Welcome Header */}
      <PageHeader
        eyebrow="Requester Workspace"
        title={`Welcome back, ${user.name}!`}
        description="Submit winter-relief requests, review AI-assisted details, and follow verification and fulfilment progress."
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
                Request Winter Essentials
              </Button>
            </Link>
          </>
        }
      />

      <ErrorAlert message={error} onRetry={refresh} />

      {/* B. Request Summary Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Total Requests"
          value={loading ? '—' : stats.total}
          hint="Submitted from your account"
          icon={ClipboardList}
          tone="navy"
          loading={loading}
        />
        <StatCard
          label="Pending Requests"
          value={loading ? '—' : stats.pending}
          hint="Awaiting NGO review"
          icon={Clock}
          tone="warning"
          loading={loading}
        />
        <StatCard
          label="Approved / In Progress"
          value={loading ? '—' : stats.inProgress}
          hint="Verified or allocated"
          icon={Truck}
          tone="orange"
          loading={loading}
        />
        <StatCard
          label="Completed Requests"
          value={loading ? '—' : stats.completed}
          hint="Delivered in full"
          icon={CheckCircle2}
          tone="success"
          loading={loading}
        />
      </div>

      {/* C. Active Request + D. Quick Actions */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-8">
          <Card
            title="Active Request"
            subtitle="Your most recent request in progress."
            action={
              activeRequest && <StatusBadge status={activeRequest.status} />
            }
          >
            {loading ? (
              <LoadingState
                variant="table"
                count={2}
                label="Loading active request..."
              />
            ) : !activeRequest ? (
              <EmptyState
                compact
                icon={HandHeart}
                title="No relief requests yet"
                description="Submit a request for blankets, winter clothes, or food to get started."
                action={
                  <Link to="/requests/new">
                    <Button variant="accent" size="md" icon={Plus}>
                      Request Winter Essentials
                    </Button>
                  </Link>
                }
              />
            ) : (
              <div className="space-y-5">
                <div className="flex flex-wrap items-start justify-between gap-4 rounded-xl border border-wl-border bg-wl-bg-subtle/60 p-4">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-base font-bold text-wl-navy">
                        {activeRequest.request_id}
                      </span>
                      <SeverityBadge severity={activeRequest.severity} />
                    </div>
                    <p className="text-sm font-medium text-wl-text">
                      {formatItemsSummary(activeRequest.items)}
                    </p>
                    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-wl-text-muted">
                      <span className="inline-flex items-center gap-1">
                        <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
                        Submitted {formatDate(activeRequest.created_at)}
                      </span>
                      {activeRequest.location?.area_label && (
                        <span className="inline-flex items-center gap-1">
                          <MapPin
                            className="h-3.5 w-3.5 text-wl-orange"
                            aria-hidden="true"
                          />
                          {activeRequest.location.area_label}
                        </span>
                      )}
                      <span className="inline-flex items-center gap-1">
                        <Users className="h-3.5 w-3.5" aria-hidden="true" />
                        {activeRequest.beneficiaries} people
                      </span>
                    </div>
                  </div>

                  <Button
                    variant="outline"
                    size="sm"
                    icon={Eye}
                    onClick={() => openRequestDetails(activeRequest)}
                  >
                    View Details
                  </Button>
                </div>

                {activeRequest.status === REQUEST_STATUS.REJECTED ? (
                  <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-800">
                    <strong>Request not approved:</strong>{' '}
                    {activeRequest.verification?.reason ||
                      'Reviewed by an NGO coordinator.'}
                  </div>
                ) : (
                  <div>
                    <div className="mb-2 flex items-center justify-between text-xs font-medium text-wl-text-muted">
                      <span>Request & delivery progress</span>
                      <span>
                        Step {getProgressIndex(activeRequest.status) + 1} of{' '}
                        {PROGRESS_STEPS.length}
                      </span>
                    </div>
                    <div className="grid grid-cols-4 gap-2">
                      {PROGRESS_STEPS.map((step, idx) => {
                        const reached =
                          idx <= getProgressIndex(activeRequest.status)
                        return (
                          <div key={step.key} className="space-y-1.5">
                            <div
                              className={`h-2 rounded-full ${
                                reached ? 'bg-wl-orange' : 'bg-slate-200'
                              }`}
                            />
                            <p
                              className={`text-xs ${
                                reached
                                  ? 'font-semibold text-wl-navy'
                                  : 'text-wl-text-subtle'
                              }`}
                            >
                              {step.label}
                            </p>
                          </div>
                        )
                      })}
                    </div>
                  </div>
                )}
              </div>
            )}
          </Card>
        </div>

        {/* D. Quick Actions */}
        <div className="lg:col-span-4">
          <Card
            title="Quick Actions"
            subtitle="Jump directly to common tasks."
            className="h-full"
          >
            <div className="space-y-3">
              <Link to="/requests/new" className="block">
                <Button variant="accent" size="md" fullWidth icon={Plus}>
                  Create New Request
                </Button>
              </Link>

              <Link to="/requests" className="block">
                <Button
                  variant="outline"
                  size="md"
                  fullWidth
                  icon={ClipboardList}
                >
                  View My Requests
                </Button>
              </Link>

              {activeRequest && (
                <Button
                  variant="secondary"
                  size="md"
                  fullWidth
                  iconRight={ArrowRight}
                  onClick={() => openRequestDetails(activeRequest)}
                >
                  Inspect Active Request
                </Button>
              )}
            </div>
          </Card>
        </div>
      </div>

      {/* E. Recent Requests Preview (links to full /requests list) */}
      <Card
        title="Recent Requests"
        subtitle="Latest submissions from your account."
        action={
          <Link to="/requests">
            <Button variant="ghost" size="sm" iconRight={ArrowRight}>
              View all ({requests.length})
            </Button>
          </Link>
        }
      >
        {loading ? (
          <LoadingState
            variant="table"
            count={3}
            label="Loading recent requests..."
          />
        ) : recentPreview.length === 0 ? (
          <EmptyState
            compact
            icon={Package}
            title="No requests submitted yet"
            description="Click Request Winter Essentials above to submit your first request."
          />
        ) : (
          <div className="overflow-x-auto rounded-xl border border-wl-border">
            <table className="w-full text-left text-sm">
              <thead className="bg-wl-bg-subtle text-xs font-semibold tracking-wider text-wl-text-muted uppercase">
                <tr>
                  <th className="px-4 py-3">Request ID</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Requested Items</th>
                  <th className="px-4 py-3">Severity</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-wl-border bg-white">
                {recentPreview.map((req) => (
                  <tr
                    key={req.request_id}
                    className="transition-colors hover:bg-wl-bg/70"
                  >
                    <td className="px-4 py-3.5 font-semibold text-wl-navy whitespace-nowrap">
                      {req.request_id}
                    </td>
                    <td className="px-4 py-3.5 text-xs text-wl-text-muted whitespace-nowrap">
                      {formatDate(req.created_at)}
                    </td>
                    <td className="px-4 py-3.5 text-wl-text">
                      {formatItemsSummary(req.items)}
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
                        onClick={() => openRequestDetails(req)}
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
      </Card>

      {/* F. Helpful Information */}
      <Card padding="md" className="border-sky-200/80 bg-sky-50/40">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white text-wl-navy shadow-2xs">
            <Info className="h-5 w-5 text-wl-orange" aria-hidden="true" />
          </div>
          <div className="space-y-2">
            <h2 className="text-sm font-semibold text-wl-navy sm:text-base">
              How requests are reviewed & delivered
            </h2>
            <div className="grid gap-3 text-xs leading-relaxed text-wl-text-muted sm:grid-cols-3 sm:text-sm">
              <div className="flex items-start gap-2">
                <ShieldCheck
                  className="mt-0.5 h-4 w-4 shrink-0 text-wl-success"
                  aria-hidden="true"
                />
                <span>
                  <strong>1. NGO Verification:</strong> Local NGO coordinators
                  review every request to confirm community need.
                </span>
              </div>
              <div className="flex items-start gap-2">
                <Package
                  className="mt-0.5 h-4 w-4 shrink-0 text-wl-orange"
                  aria-hidden="true"
                />
                <span>
                  <strong>2. Depot Allocation:</strong> Blankets, clothes, and
                  food are matched from the nearest stocked depot.
                </span>
              </div>
              <div className="flex items-start gap-2">
                <Truck
                  className="mt-0.5 h-4 w-4 shrink-0 text-wl-navy"
                  aria-hidden="true"
                />
                <span>
                  <strong>3. Volunteer Delivery:</strong> Assigned volunteers
                  deliver essentials and upload handover proof.
                </span>
              </div>
            </div>
          </div>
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
