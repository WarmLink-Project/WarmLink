import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  CheckCircle2,
  Clock,
  Eye,
  MapPin,
  RefreshCw,
  Search,
  Truck,
  UserCheck,
} from 'lucide-react'
import { api } from '../../services'
import { DELIVERY_STATUS, RESOURCE_TYPE } from '../../constants/enums'
import {
  Button,
  Card,
  EmptyState,
  ErrorAlert,
  LoadingState,
  Modal,
  PageHeader,
  StatCard,
  StatusBadge,
} from '../../components'

const VOLUNTEERS = [
  { user_id: 'USR-4001', name: 'Demo Volunteer 1' },
  { user_id: 'USR-4002', name: 'Demo Volunteer 2' },
]

const DEPOTS = {
  'DEP-0001': 'Connaught Place',
  'DEP-0002': 'Rohini',
  'DEP-0003': 'Dwarka',
}

const RESOURCE_NAMES = {
  [RESOURCE_TYPE.BLANKETS]: 'Blankets',
  [RESOURCE_TYPE.WINTER_CLOTHES]: 'Winter Clothes',
  [RESOURCE_TYPE.FOOD]: 'Food',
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

export default function DeliveryManagement() {
  const [allocations, setAllocations] = useState([])
  const [deliveries, setDeliveries] = useState([])
  const [selectedKey, setSelectedKey] = useState('')
  const [volunteerId, setVolunteerId] = useState('USR-4001')
  const [notes, setNotes] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('ALL')

  const [selectedDelivery, setSelectedDelivery] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState('')

  const fetchAll = useCallback(async () => {
    const [allocationResult, deliveryResult] = await Promise.all([
      api.allocations.list(),
      api.deliveries.list(),
    ])
    return {
      allocations: allocationResult.items || [],
      deliveries: deliveryResult.items || [],
    }
  }, [])

  useEffect(() => {
    let active = true

    fetchAll()
      .then((res) => {
        if (!active) return
        setAllocations(res.allocations)
        setDeliveries(res.deliveries)
        setError('')
      })
      .catch((err) => {
        if (!active) return
        setError(err.message || 'Unable to load delivery information')
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [fetchAll])

  async function refresh() {
    setLoading(true)
    setError('')
    try {
      const res = await fetchAll()
      setAllocations(res.allocations)
      setDeliveries(res.deliveries)
    } catch (err) {
      setError(err.message || 'Unable to load delivery information')
    } finally {
      setLoading(false)
    }
  }

  async function openDeliveryDetails(delivery) {
    setSelectedDelivery(delivery)
    setDetailError('')
    setDetailLoading(true)
    try {
      const fresh = await api.deliveries.get(delivery.delivery_id)
      setSelectedDelivery(fresh)
    } catch (err) {
      setDetailError(err.message || 'Could not load delivery details')
    } finally {
      setDetailLoading(false)
    }
  }

  // Group committed allocation lines by request and depot.
  const groups = useMemo(() => {
    const result = []

    allocations
      .filter((allocation) => allocation.status === 'COMMITTED')
      .forEach((allocation) => {
        const groupedLines = new Map()

        ;(allocation.lines || []).forEach((line) => {
          if (!line.depot_id) return

          const key = `${allocation.allocation_id}|${line.request_id}|${line.depot_id}`

          if (!groupedLines.has(key)) {
            groupedLines.set(key, {
              key,
              allocation_id: allocation.allocation_id,
              request_id: line.request_id,
              depot_id: line.depot_id,
              items: [],
            })
          }

          const group = groupedLines.get(key)
          const existing = group.items.find(
            (item) => item.resource_type === line.resource_type,
          )

          if (existing) {
            existing.quantity += line.quantity
          } else {
            group.items.push({
              resource_type: line.resource_type,
              quantity: line.quantity,
            })
          }
        })

        result.push(...groupedLines.values())
      })

    return result
  }, [allocations])

  const isAlreadyAssigned = useCallback(
    (group) =>
      deliveries.some(
        (delivery) =>
          delivery.allocation_id === group.allocation_id &&
          delivery.request_id === group.request_id &&
          delivery.depot_id === group.depot_id,
      ),
    [deliveries],
  )

  const awaitingAssignmentCount = useMemo(
    () => groups.filter((g) => !isAlreadyAssigned(g)).length,
    [groups, isAlreadyAssigned],
  )

  const selectedGroup = groups.find((group) => group.key === selectedKey)

  async function createDelivery(event) {
    event.preventDefault()

    if (!selectedGroup) {
      setError('Please select an allocation first.')
      return
    }

    if (isAlreadyAssigned(selectedGroup)) {
      setError(
        'A delivery has already been assigned for this request and depot.',
      )
      return
    }

    try {
      setSaving(true)
      setError('')
      setSuccess('')

      const result = await api.deliveries.create({
        allocation_id: selectedGroup.allocation_id,
        request_id: selectedGroup.request_id,
        depot_id: selectedGroup.depot_id,
        volunteer_id: volunteerId,
        notes: notes.trim(),
      })

      setSuccess(`Delivery ${result.delivery_id} assigned successfully.`)
      setSelectedKey('')
      setNotes('')
      await refresh()
    } catch (err) {
      setError(err.message || 'Unable to assign delivery')
    } finally {
      setSaving(false)
    }
  }

  const stats = useMemo(() => {
    const inProgress = deliveries.filter((d) =>
      [
        DELIVERY_STATUS.ASSIGNED,
        DELIVERY_STATUS.ACCEPTED,
        DELIVERY_STATUS.PICKED_UP,
        DELIVERY_STATUS.IN_TRANSIT,
      ].includes(d.status),
    ).length
    const completed = deliveries.filter(
      (d) => d.status === DELIVERY_STATUS.DELIVERED,
    ).length
    return {
      awaiting: awaitingAssignmentCount,
      total: deliveries.length,
      inProgress,
      completed,
    }
  }, [deliveries, awaitingAssignmentCount])

  const filteredDeliveries = useMemo(() => {
    const q = search.trim().toLowerCase()
    return deliveries.filter((d) => {
      const volName = (
        VOLUNTEERS.find((v) => v.user_id === d.volunteer_id)?.name ||
        d.volunteer_id
      ).toLowerCase()
      const depotName = (DEPOTS[d.depot_id] || d.depot_id).toLowerCase()
      const matchesSearch =
        !q ||
        d.delivery_id.toLowerCase().includes(q) ||
        d.request_id.toLowerCase().includes(q) ||
        volName.includes(q) ||
        depotName.includes(q)
      const matchesStatus = statusFilter === 'ALL' || d.status === statusFilter
      return matchesSearch && matchesStatus
    })
  }, [deliveries, search, statusFilter])

  const selectClass =
    'w-full rounded-xl border border-wl-border-strong bg-white px-3.5 py-2.5 text-sm text-wl-text focus:border-wl-navy focus:outline-none'

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="NGO Command Centre"
        title="Delivery Management"
        description="Assign committed depot allocations to local volunteers and monitor last-mile delivery status."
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

      <ErrorAlert message={error} onDismiss={() => setError('')} />

      {success && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-xl border border-wl-success-border bg-wl-success-bg px-4 py-3 text-sm font-medium text-wl-success"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{success}</span>
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Awaiting Assignment"
          value={loading ? '—' : stats.awaiting}
          hint="Unassigned allocation groups"
          icon={Clock}
          tone={stats.awaiting > 0 ? 'warning' : 'neutral'}
          loading={loading}
        />
        <StatCard
          label="Total Deliveries"
          value={loading ? '—' : stats.total}
          icon={Truck}
          tone="navy"
          loading={loading}
        />
        <StatCard
          label="In Progress"
          value={loading ? '—' : stats.inProgress}
          icon={UserCheck}
          tone="orange"
          loading={loading}
        />
        <StatCard
          label="Delivered"
          value={loading ? '—' : stats.completed}
          icon={CheckCircle2}
          tone="success"
          loading={loading}
        />
      </div>

      {/* Assign Volunteer Form */}
      <Card
        title="Assign a Volunteer"
        subtitle="Select a committed allocation group and dispatch a local volunteer."
      >
        {loading ? (
          <LoadingState
            variant="table"
            count={2}
            label="Loading committed allocations..."
          />
        ) : groups.length === 0 ? (
          <EmptyState
            compact
            icon={Truck}
            title="No committed allocations available"
            description="Commit an allocation plan on the Allocation page before assigning deliveries."
          />
        ) : (
          <form onSubmit={createDelivery} className="space-y-4 text-sm">
            <div>
              <label className="mb-1.5 block font-medium text-wl-navy">
                Allocation, Request & Pickup Depot
              </label>
              <select
                value={selectedKey}
                onChange={(event) => setSelectedKey(event.target.value)}
                required
                className={selectClass}
              >
                <option value="">Select an allocation group</option>
                {groups.map((group) => (
                  <option key={group.key} value={group.key}>
                    {group.allocation_id} | {group.request_id} |{' '}
                    {DEPOTS[group.depot_id] || group.depot_id}
                    {isAlreadyAssigned(group) ? ' (Already assigned)' : ''}
                  </option>
                ))}
              </select>
            </div>

            {selectedGroup && (
              <div className="rounded-xl border border-wl-border bg-wl-bg-subtle/70 p-4">
                <p className="text-xs font-semibold text-wl-text-subtle uppercase">
                  Resources to Deliver
                </p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {selectedGroup.items.map((item) => (
                    <span
                      key={item.resource_type}
                      className="rounded-lg border border-wl-border bg-white px-3 py-1.5 text-sm text-wl-navy"
                    >
                      {RESOURCE_NAMES[item.resource_type] || item.resource_type}
                      : <strong>{item.quantity}</strong>
                    </span>
                  ))}
                </div>
              </div>
            )}

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1.5 block font-medium text-wl-navy">
                  Assign Volunteer
                </label>
                <select
                  value={volunteerId}
                  onChange={(event) => setVolunteerId(event.target.value)}
                  required
                  className={selectClass}
                >
                  {VOLUNTEERS.map((volunteer) => (
                    <option key={volunteer.user_id} value={volunteer.user_id}>
                      {volunteer.name} ({volunteer.user_id})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1.5 block font-medium text-wl-navy">
                  Delivery Notes (optional)
                </label>
                <input
                  value={notes}
                  onChange={(event) => setNotes(event.target.value)}
                  placeholder="Instructions for pickup or drop-off..."
                  className={selectClass}
                />
              </div>
            </div>

            <Button
              type="submit"
              variant="accent"
              size="md"
              loading={saving}
              disabled={!selectedGroup || isAlreadyAssigned(selectedGroup)}
            >
              {saving ? 'Assigning...' : 'Assign Delivery'}
            </Button>
          </form>
        )}
      </Card>

      {/* Existing Deliveries */}
      <Card
        title="Delivery Assignments"
        subtitle={`${filteredDeliveries.length} of ${deliveries.length} deliveries shown`}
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
              placeholder="Search delivery ID, request ID, volunteer..."
              aria-label="Search deliveries"
              className="w-full rounded-xl border border-wl-border-strong bg-white py-2 pr-3 pl-9 text-sm text-wl-text focus:border-wl-navy focus:outline-none"
            />
          </div>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter by delivery status"
            className="rounded-xl border border-wl-border-strong bg-white px-3.5 py-2 text-sm text-wl-text focus:border-wl-navy focus:outline-none"
          >
            <option value="ALL">All statuses</option>
            {Object.values(DELIVERY_STATUS).map((s) => (
              <option key={s} value={s}>
                {s.replaceAll('_', ' ')}
              </option>
            ))}
          </select>
        </div>

        <div className="mt-5">
          {loading ? (
            <LoadingState
              variant="table"
              count={4}
              label="Loading deliveries..."
            />
          ) : filteredDeliveries.length === 0 ? (
            <EmptyState
              compact
              icon={Truck}
              title="No deliveries found"
              description="Assign a volunteer to a committed allocation above."
            />
          ) : (
            <div className="overflow-x-auto rounded-xl border border-wl-border">
              <table className="w-full text-left text-sm">
                <thead className="bg-wl-bg-subtle text-xs font-semibold tracking-wider text-wl-text-muted uppercase">
                  <tr>
                    <th className="px-4 py-3">Delivery</th>
                    <th className="px-4 py-3">Request</th>
                    <th className="px-4 py-3">Volunteer</th>
                    <th className="px-4 py-3">Depot</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-wl-border bg-white">
                  {filteredDeliveries.map((delivery) => (
                    <tr
                      key={delivery.delivery_id}
                      className="transition-colors hover:bg-wl-bg/70"
                    >
                      <td className="px-4 py-3.5 font-semibold text-wl-navy whitespace-nowrap">
                        {delivery.delivery_id}
                      </td>
                      <td className="px-4 py-3.5 text-wl-text whitespace-nowrap">
                        {delivery.request_id}
                      </td>
                      <td className="px-4 py-3.5 text-wl-text-muted">
                        {VOLUNTEERS.find(
                          (v) => v.user_id === delivery.volunteer_id,
                        )?.name || delivery.volunteer_id}
                      </td>
                      <td className="px-4 py-3.5 text-wl-text-muted whitespace-nowrap">
                        {DEPOTS[delivery.depot_id] || delivery.depot_id}
                      </td>
                      <td className="px-4 py-3.5">
                        <StatusBadge status={delivery.status} />
                      </td>
                      <td className="px-4 py-3.5 text-right">
                        <Button
                          variant="ghost"
                          size="sm"
                          icon={Eye}
                          onClick={() => openDeliveryDetails(delivery)}
                        >
                          Details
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

      {/* Delivery Details Modal */}
      <Modal
        open={Boolean(selectedDelivery)}
        onClose={() => setSelectedDelivery(null)}
        size="lg"
        title={
          selectedDelivery
            ? `Delivery ${selectedDelivery.delivery_id}`
            : 'Delivery Details'
        }
        description={
          selectedDelivery
            ? `Request ${selectedDelivery.request_id} · Assigned ${formatDate(selectedDelivery.created_at)}`
            : ''
        }
        footer={
          <Button variant="outline" onClick={() => setSelectedDelivery(null)}>
            Close
          </Button>
        }
      >
        {detailLoading ? (
          <LoadingState label="Loading delivery details..." />
        ) : (
          <div className="space-y-4 text-sm">
            <ErrorAlert message={detailError} />
            {selectedDelivery && (
              <>
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={selectedDelivery.status} />
                  <span className="text-xs text-wl-text-muted">
                    Volunteer:{' '}
                    {VOLUNTEERS.find(
                      (v) => v.user_id === selectedDelivery.volunteer_id,
                    )?.name || selectedDelivery.volunteer_id}
                  </span>
                </div>

                <div className="grid gap-3 rounded-xl border border-wl-border bg-wl-bg-subtle/60 p-4 sm:grid-cols-2">
                  <div>
                    <p className="text-xs font-semibold text-wl-text-subtle uppercase">
                      Pickup Depot
                    </p>
                    <p className="mt-1 inline-flex items-center gap-1 font-medium text-wl-navy">
                      <MapPin
                        className="h-3.5 w-3.5 text-wl-orange"
                        aria-hidden="true"
                      />
                      {DEPOTS[selectedDelivery.depot_id] ||
                        selectedDelivery.depot_id}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs font-semibold text-wl-text-subtle uppercase">
                      Drop Location
                    </p>
                    <p className="mt-1 font-medium text-wl-text">
                      {selectedDelivery.drop_location?.address ||
                        'Address unavailable'}
                    </p>
                  </div>
                </div>

                <div className="divide-y divide-wl-border rounded-xl border border-wl-border">
                  {(selectedDelivery.items || []).map((item) => (
                    <div
                      key={item.resource_type}
                      className="flex items-center justify-between px-4 py-2.5"
                    >
                      <span className="font-medium text-wl-navy">
                        {RESOURCE_NAMES[item.resource_type] ||
                          item.resource_type}
                      </span>
                      <strong>{item.quantity} units</strong>
                    </div>
                  ))}
                </div>

                {selectedDelivery.proof_url && (
                  <div>
                    <p className="mb-2 text-xs font-semibold text-wl-text-subtle uppercase">
                      Proof of Delivery
                    </p>
                    <img
                      src={selectedDelivery.proof_url}
                      alt="Delivery proof"
                      className="max-h-56 rounded-xl border border-wl-border object-cover"
                    />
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
