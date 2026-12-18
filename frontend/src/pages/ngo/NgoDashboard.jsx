import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Boxes,
  CheckCircle2,
  ClipboardList,
  Clock,
  GitFork,
  MapPin,
  RefreshCw,
  Truck,
} from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import { api } from '../../services'
import {
  DELIVERY_STATUS,
  REQUEST_STATUS,
  RESOURCE_TYPE,
} from '../../constants/enums'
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
  })
}

export default function NgoDashboard() {
  const { user } = useAuth()
  const [requests, setRequests] = useState([])
  const [inventory, setInventory] = useState([])
  const [deliveries, setDeliveries] = useState([])
  const [audit, setAudit] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadAll = useCallback(async () => {
    const [reqRes, invRes, delRes, audRes] = await Promise.all([
      api.requests.list(),
      api.inventory.list(),
      api.deliveries.list(),
      api.audit.list(),
    ])
    return {
      requests: reqRes.items || [],
      inventory: invRes.items || [],
      deliveries: delRes.items || [],
      audit: audRes.items || [],
    }
  }, [])

  useEffect(() => {
    let active = true

    loadAll()
      .then((res) => {
        if (!active) return
        setRequests(res.requests)
        setInventory(res.inventory)
        setDeliveries(res.deliveries)
        setAudit(res.audit)
        setError('')
      })
      .catch((err) => {
        if (!active) return
        setError(err.message || 'Unable to load NGO command centre data')
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [loadAll])

  async function refresh() {
    setLoading(true)
    setError('')
    try {
      const res = await loadAll()
      setRequests(res.requests)
      setInventory(res.inventory)
      setDeliveries(res.deliveries)
      setAudit(res.audit)
    } catch (err) {
      setError(err.message || 'Unable to load NGO command centre data')
    } finally {
      setLoading(false)
    }
  }

  const metrics = useMemo(() => {
    const pending = requests.filter(
      (r) => r.status === REQUEST_STATUS.PENDING_VERIFICATION,
    ).length
    const approved = requests.filter((r) =>
      [
        REQUEST_STATUS.APPROVED,
        REQUEST_STATUS.ALLOCATED,
        REQUEST_STATUS.PARTIALLY_FULFILLED,
      ].includes(r.status),
    ).length
    const allocatedUnits = requests.reduce(
      (sum, r) =>
        sum +
        (r.items || []).reduce(
          (acc, i) => acc + Number(i.quantity_allocated || 0),
          0,
        ),
      0,
    )
    const inProgressDeliveries = deliveries.filter(
      (d) => d.status !== DELIVERY_STATUS.DELIVERED,
    ).length
    const completedDeliveries = deliveries.filter(
      (d) => d.status === DELIVERY_STATUS.DELIVERED,
    ).length
    const lowStock = inventory.filter(
      (i) => Number(i.quantity_available) <= 10,
    )

    return {
      totalRequests: requests.length,
      pending,
      approved,
      allocatedUnits,
      inProgressDeliveries,
      completedDeliveries,
      lowStock,
    }
  }, [requests, inventory, deliveries])

  const recentRequests = useMemo(
    () =>
      [...requests]
        .sort((a, b) => new Date(b.created_at) - new Date(a.created_at))
        .slice(0, 5),
    [requests],
  )

  const recentAudit = useMemo(() => audit.slice(0, 5), [audit])

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="NGO Command Centre"
        title={`Welcome, ${user.name}`}
        description="Coordinate winter-relief requests, depot inventory, allocations, and last-mile volunteer deliveries."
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
            <Link to="/ngo/requests">
              <Button variant="accent" size="md" iconRight={ArrowRight}>
                Review Requests
              </Button>
            </Link>
          </>
        }
      />

      <ErrorAlert message={error} onRetry={refresh} />

      {/* KPI Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <StatCard
          label="Total Requests"
          value={loading ? '—' : metrics.totalRequests}
          hint={`${metrics.approved} approved or allocated`}
          icon={ClipboardList}
          tone="navy"
          loading={loading}
        />
        <StatCard
          label="Pending Verification"
          value={loading ? '—' : metrics.pending}
          hint="Awaiting coordinator review"
          icon={Clock}
          tone={metrics.pending > 0 ? 'warning' : 'neutral'}
          loading={loading}
        />
        <StatCard
          label="Allocated Resources"
          value={loading ? '—' : metrics.allocatedUnits}
          hint="Units committed to requests"
          icon={GitFork}
          tone="orange"
          loading={loading}
        />
        <StatCard
          label="Deliveries In Progress"
          value={loading ? '—' : metrics.inProgressDeliveries}
          hint="Assigned or in transit"
          icon={Truck}
          tone="navy"
          loading={loading}
        />
        <StatCard
          label="Completed Deliveries"
          value={loading ? '—' : metrics.completedDeliveries}
          hint="Delivered with proof"
          icon={CheckCircle2}
          tone="success"
          loading={loading}
        />
        <StatCard
          label="Low-Stock Alerts"
          value={loading ? '—' : metrics.lowStock.length}
          hint="Depot records ≤ 10 units"
          icon={AlertTriangle}
          tone={metrics.lowStock.length > 0 ? 'warning' : 'neutral'}
          loading={loading}
        />
      </div>

      {/* Quick Actions */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Link to="/ngo/requests" className="block">
          <Card interactive padding="sm" className="h-full">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-wl-orange-soft text-wl-orange">
                <ClipboardList className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <p className="font-semibold text-wl-navy">Verify Requests</p>
                <p className="text-xs text-wl-text-subtle">
                  {metrics.pending} pending review
                </p>
              </div>
            </div>
          </Card>
        </Link>

        <Link to="/inventory" className="block">
          <Card interactive padding="sm" className="h-full">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-wl-navy">
                <Boxes className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <p className="font-semibold text-wl-navy">Manage Inventory</p>
                <p className="text-xs text-wl-text-subtle">
                  {inventory.length} depot stock records
                </p>
              </div>
            </div>
          </Card>
        </Link>

        <Link to="/allocation" className="block">
          <Card interactive padding="sm" className="h-full">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-wl-orange-soft text-wl-orange">
                <GitFork className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <p className="font-semibold text-wl-navy">Run Allocation</p>
                <p className="text-xs text-wl-text-subtle">
                  Simulate & commit plans
                </p>
              </div>
            </div>
          </Card>
        </Link>

        <Link to="/delivery-management" className="block">
          <Card interactive padding="sm" className="h-full">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-wl-success-bg text-wl-success">
                <Truck className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <p className="font-semibold text-wl-navy">Assign Deliveries</p>
                <p className="text-xs text-wl-text-subtle">
                  Dispatch local volunteers
                </p>
              </div>
            </div>
          </Card>
        </Link>
      </div>

      {/* Recent Requests + Activity & Alerts */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <Card
            title="Recent Requests"
            subtitle="Latest relief requests across all areas."
            action={
              <Link to="/ngo/requests">
                <Button variant="ghost" size="sm" iconRight={ArrowRight}>
                  View all
                </Button>
              </Link>
            }
          >
            {loading ? (
              <LoadingState
                variant="table"
                count={4}
                label="Loading recent requests..."
              />
            ) : recentRequests.length === 0 ? (
              <EmptyState
                compact
                icon={ClipboardList}
                title="No relief requests yet"
                description="Submitted requests will appear here for verification."
              />
            ) : (
              <div className="divide-y divide-wl-border">
                {recentRequests.map((req) => (
                  <div
                    key={req.request_id}
                    className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
                  >
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-wl-navy">
                          {req.request_id}
                        </span>
                        <SeverityBadge severity={req.severity} />
                        <span className="inline-flex items-center gap-1 text-xs text-wl-text-subtle">
                          <MapPin className="h-3 w-3" aria-hidden="true" />
                          {req.location?.area_label || 'Delhi'}
                        </span>
                      </div>
                      <p className="mt-0.5 truncate text-xs text-wl-text-muted">
                        {formatItems(req.items)} · {req.beneficiaries} people
                      </p>
                    </div>
                    <StatusBadge status={req.status} />
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>

        <div className="space-y-6 lg:col-span-5">
          <Card
            title="Recent Operational Activity"
            subtitle="Latest audited actions."
            action={
              <Link to="/audit">
                <Button variant="ghost" size="sm" iconRight={ArrowRight}>
                  Audit log
                </Button>
              </Link>
            }
          >
            {loading ? (
              <LoadingState
                variant="table"
                count={3}
                label="Loading activity..."
              />
            ) : recentAudit.length === 0 ? (
              <EmptyState
                compact
                icon={Activity}
                title="No activity recorded yet"
                description="Approvals, allocations, and deliveries are logged here."
              />
            ) : (
              <div className="divide-y divide-wl-border">
                {recentAudit.map((evt) => (
                  <div
                    key={evt.audit_id}
                    className="flex items-center justify-between gap-2 py-2.5 text-xs first:pt-0 last:pb-0"
                  >
                    <div className="min-w-0">
                      <p className="truncate font-semibold text-wl-navy">
                        {evt.action.replaceAll('_', ' ')}
                      </p>
                      <p className="text-wl-text-subtle">
                        {evt.entity_id} · by {evt.actor_id}
                      </p>
                    </div>
                    <span className="shrink-0 text-wl-text-subtle">
                      {formatDate(evt.created_at)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </Card>

          {!loading && metrics.lowStock.length > 0 && (
            <Card
              padding="sm"
              className="border-amber-200 bg-amber-50/70"
            >
              <div className="flex items-start gap-2.5">
                <AlertTriangle
                  className="mt-0.5 h-5 w-5 shrink-0 text-amber-700"
                  aria-hidden="true"
                />
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-semibold text-amber-950">
                    {metrics.lowStock.length} Low-Stock Alert
                    {metrics.lowStock.length > 1 ? 's' : ''}
                  </p>
                  <p className="mt-0.5 text-xs text-amber-800">
                    {metrics.lowStock
                      .map(
                        (i) =>
                          `${RESOURCE_LABELS[i.resource_type] || i.resource_type} at ${i.depot_name} (${i.quantity_available})`,
                      )
                      .join(' · ')}
                  </p>
                  <Link to="/inventory" className="mt-2 inline-block">
                    <Button
                      variant="outline"
                      size="sm"
                      className="border-amber-300 bg-white text-amber-900 hover:bg-amber-100"
                    >
                      Inspect Inventory
                    </Button>
                  </Link>
                </div>
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}
