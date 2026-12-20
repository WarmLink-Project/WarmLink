import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowRight,
  Boxes,
  CheckCircle2,
  Eye,
  Layers,
  MapPin,
  Package,
  RefreshCw,
  Search,
  Shirt,
  Utensils,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { api } from '../services'
import { RESOURCE_TYPE, ROLE } from '../constants/enums'
import {
  Button,
  Card,
  EmptyState,
  ErrorAlert,
  LoadingState,
  Modal,
  PageHeader,
  StatCard,
} from '../components'

const RESOURCE_META = {
  [RESOURCE_TYPE.BLANKETS]: {
    label: 'Blankets',
    subtitle: 'Heavy woollen & thermal blankets',
    icon: Layers,
    badgeTone: 'bg-slate-100 text-wl-navy',
  },
  [RESOURCE_TYPE.WINTER_CLOTHES]: {
    label: 'Winter Clothes',
    subtitle: 'Sweaters, jackets & warm layers',
    icon: Shirt,
    badgeTone: 'bg-wl-orange-soft text-wl-orange',
  },
  [RESOURCE_TYPE.FOOD]: {
    label: 'Food',
    subtitle: 'Essential rations & warm meal kits',
    icon: Utensils,
    badgeTone: 'bg-wl-success-bg text-wl-success',
  },
}

const LOW_STOCK_THRESHOLD = 10

function formatUpdated(iso) {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

function StockStatusBadge({ quantity }) {
  if (quantity <= 0) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-red-200 bg-red-50 px-2.5 py-0.5 text-xs font-medium text-red-800">
        <span className="h-1.5 w-1.5 rounded-full bg-red-600" aria-hidden="true" />
        Out of stock
      </span>
    )
  }

  if (quantity <= LOW_STOCK_THRESHOLD) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800">
        <span className="h-1.5 w-1.5 rounded-full bg-amber-500" aria-hidden="true" />
        Low stock
      </span>
    )
  }

  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-wl-success-border bg-wl-success-bg px-2.5 py-0.5 text-xs font-medium text-wl-success">
      <span className="h-1.5 w-1.5 rounded-full bg-emerald-600" aria-hidden="true" />
      Available
    </span>
  )
}

export default function Inventory() {
  const { user } = useAuth()
  const isNgo = user?.role === ROLE.NGO

  const [inventory, setInventory] = useState([])
  const [totals, setTotals] = useState({})
  const [resourceStats, setResourceStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [search, setSearch] = useState('')
  const [resourceFilter, setResourceFilter] = useState('ALL')
  const [depotFilter, setDepotFilter] = useState('ALL')
  const [statusFilter, setStatusFilter] = useState('ALL')

  const [selectedItem, setSelectedItem] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState('')

  const fetchInventoryData = useCallback(async () => {
    const [invResult, analyticsResult] = await Promise.all([
      api.inventory.list(),
      isNgo ? api.analytics.resources().catch(() => null) : Promise.resolve(null),
    ])

    return {
      items: invResult.items || [],
      totals: invResult.totals || {},
      resources: analyticsResult?.resources || null,
    }
  }, [isNgo])

  useEffect(() => {
    let active = true

    fetchInventoryData()
      .then((data) => {
        if (!active) return
        setInventory(data.items)
        setTotals(data.totals)
        setResourceStats(data.resources)
        setError('')
      })
      .catch((err) => {
        if (!active) return
        setError(err.message || 'Unable to load inventory')
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [fetchInventoryData])

  async function refreshInventory() {
    setLoading(true)
    setError('')
    try {
      const data = await fetchInventoryData()
      setInventory(data.items)
      setTotals(data.totals)
      setResourceStats(data.resources)
    } catch (err) {
      setError(err.message || 'Unable to load inventory')
    } finally {
      setLoading(false)
    }
  }

  async function openDetails(item) {
    setSelectedItem(item)
    setDetailError('')
    setDetailLoading(true)
    try {
      const fresh = await api.inventory.get(item.inventory_id)
      setSelectedItem(fresh)
    } catch (err) {
      setDetailError(err.message || 'Could not load latest item details')
    } finally {
      setDetailLoading(false)
    }
  }

  const depots = useMemo(() => {
    const seen = new Map()
    inventory.forEach((item) => {
      if (!seen.has(item.depot_id)) {
        seen.set(item.depot_id, item.depot_name || item.depot_id)
      }
    })
    return Array.from(seen.entries())
  }, [inventory])

  const totalAvailable = useMemo(
    () =>
      Object.values(totals).reduce((sum, count) => sum + Number(count || 0), 0),
    [totals],
  )

  const totalAllocated = useMemo(() => {
    if (!resourceStats) return null
    return resourceStats.reduce(
      (sum, row) => sum + Number(row.allocated || 0),
      0,
    )
  }, [resourceStats])

  const lowStockItems = useMemo(
    () =>
      inventory.filter(
        (item) => Number(item.quantity_available) <= LOW_STOCK_THRESHOLD,
      ),
    [inventory],
  )

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase()

    return inventory.filter((item) => {
      const meta = RESOURCE_META[item.resource_type]
      const itemLabel = (meta?.label || item.resource_type).toLowerCase()
      const depotName = (item.depot_name || '').toLowerCase()
      const depotId = (item.depot_id || '').toLowerCase()
      const invId = (item.inventory_id || '').toLowerCase()

      const matchesSearch =
        !query ||
        depotName.includes(query) ||
        depotId.includes(query) ||
        invId.includes(query) ||
        itemLabel.includes(query)

      const matchesResource =
        resourceFilter === 'ALL' || item.resource_type === resourceFilter

      const matchesDepot =
        depotFilter === 'ALL' || item.depot_id === depotFilter

      const qty = Number(item.quantity_available)
      const matchesStatus =
        statusFilter === 'ALL' ||
        (statusFilter === 'LOW' && qty <= LOW_STOCK_THRESHOLD) ||
        (statusFilter === 'AVAILABLE' && qty > LOW_STOCK_THRESHOLD)

      return (
        matchesSearch && matchesResource && matchesDepot && matchesStatus
      )
    })
  }, [inventory, search, resourceFilter, depotFilter, statusFilter])

  const hasActiveFilters =
    Boolean(search.trim()) ||
    resourceFilter !== 'ALL' ||
    depotFilter !== 'ALL' ||
    statusFilter !== 'ALL'

  function clearFilters() {
    setSearch('')
    setResourceFilter('ALL')
    setDepotFilter('ALL')
    setStatusFilter('ALL')
  }

  const selectClass =
    'rounded-xl border border-wl-border-strong bg-white px-3.5 py-2 text-sm text-wl-text focus:border-wl-navy focus:outline-none'

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Depot Stock & Supplies"
        title="Inventory Management"
        description="Manage and monitor available winter-relief essentials across regional depots."
        actions={
          <>
            <Button
              variant="outline"
              size="md"
              icon={RefreshCw}
              loading={loading}
              onClick={refreshInventory}
            >
              Refresh
            </Button>

            {isNgo ? (
              <Link to="/allocation">
                <Button variant="accent" size="md" iconRight={ArrowRight}>
                  Allocate Stock
                </Button>
              </Link>
            ) : (
              <Link to="/donations/new">
                <Button variant="accent" size="md" iconRight={ArrowRight}>
                  Donate Essentials
                </Button>
              </Link>
            )}
          </>
        }
      />

      <ErrorAlert message={error} onRetry={refreshInventory} />

      {/* Inventory Overview */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Total Items"
          value={loading ? '—' : inventory.length}
          hint={`Across ${depots.length || 3} active depots`}
          icon={Package}
          tone="navy"
          loading={loading}
        />
        <StatCard
          label="Available Stock"
          value={loading ? '—' : totalAvailable}
          hint="Units ready for dispatch"
          icon={Boxes}
          tone="success"
          loading={loading}
        />
        <StatCard
          label="Allocated Items"
          value={
            loading
              ? '—'
              : totalAllocated !== null
                ? totalAllocated
                : 'NGO only'
          }
          hint={
            isNgo
              ? 'Committed to relief requests'
              : 'Visible to NGO coordinators'
          }
          icon={CheckCircle2}
          tone="orange"
          loading={loading}
        />
        <StatCard
          label="Low Stock Items"
          value={loading ? '—' : lowStockItems.length}
          hint={`Records at or below ${LOW_STOCK_THRESHOLD} units`}
          icon={AlertTriangle}
          tone={lowStockItems.length > 0 ? 'warning' : 'neutral'}
          loading={loading}
        />
      </div>

      {/* Category Breakdown */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {Object.entries(RESOURCE_META).map(([type, meta]) => {
          const Icon = meta.icon
          const availableCount = Number(totals[type] ?? 0)
          const categoryAnalytics = resourceStats?.find(
            (r) => r.resource_type === type,
          )

          return (
            <Card key={type} padding="sm" interactive>
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div
                    className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${meta.badgeTone}`}
                  >
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <div>
                    <h2 className="text-sm font-semibold text-wl-navy">
                      {meta.label}
                    </h2>
                    <p className="text-xs text-wl-text-subtle">
                      {meta.subtitle}
                    </p>
                  </div>
                </div>
                <span className="text-2xl font-bold text-wl-navy tabular-nums">
                  {loading ? '—' : availableCount}
                </span>
              </div>

              {categoryAnalytics && (
                <div className="mt-3 flex items-center justify-between border-t border-wl-border pt-2.5 text-xs text-wl-text-muted">
                  <span>Requested: {categoryAnalytics.requested}</span>
                  <span>Allocated: {categoryAnalytics.allocated}</span>
                  <span>Delivered: {categoryAnalytics.delivered}</span>
                </div>
              )}
            </Card>
          )
        })}
      </div>

      {/* Low Stock Alert Strip */}
      {!loading && lowStockItems.length > 0 && (
        <Card
          padding="sm"
          className="border-amber-200 bg-amber-50/70"
        >
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-2.5">
              <AlertTriangle
                className="mt-0.5 h-5 w-5 shrink-0 text-amber-700"
                aria-hidden="true"
              />
              <div>
                <h2 className="text-sm font-semibold text-amber-950">
                  Low stock alert ({lowStockItems.length}{' '}
                  {lowStockItems.length === 1 ? 'record' : 'records'})
                </h2>
                <p className="mt-0.5 text-xs text-amber-800">
                  {lowStockItems
                    .map(
                      (i) =>
                        `${RESOURCE_META[i.resource_type]?.label || i.resource_type} at ${i.depot_name} (${i.quantity_available} left)`,
                    )
                    .join(' · ')}
                </p>
              </div>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setStatusFilter('LOW')}
              className="shrink-0 border-amber-300 bg-white text-amber-900 hover:bg-amber-100"
            >
              Filter low stock
            </Button>
          </div>
        </Card>
      )}

      {/* Inventory Controls & Table */}
      <Card
        title="Depot Stock Directory"
        subtitle="Filter by category, depot location, or stock threshold."
        action={
          hasActiveFilters && (
            <Button variant="ghost" size="sm" onClick={clearFilters}>
              Clear filters
            </Button>
          )
        }
      >
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="relative sm:col-span-2 lg:col-span-1">
            <Search
              className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-wl-text-subtle"
              aria-hidden="true"
            />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search item, depot, ID..."
              aria-label="Search inventory"
              className="w-full rounded-xl border border-wl-border-strong bg-white py-2 pr-3 pl-9 text-sm text-wl-text focus:border-wl-navy focus:outline-none"
            />
          </div>

          <select
            value={resourceFilter}
            onChange={(e) => setResourceFilter(e.target.value)}
            aria-label="Filter by category"
            className={selectClass}
          >
            <option value="ALL">All categories</option>
            {Object.entries(RESOURCE_META).map(([value, meta]) => (
              <option key={value} value={value}>
                {meta.label}
              </option>
            ))}
          </select>

          <select
            value={depotFilter}
            onChange={(e) => setDepotFilter(e.target.value)}
            aria-label="Filter by depot"
            className={selectClass}
          >
            <option value="ALL">All depots</option>
            {depots.map(([id, name]) => (
              <option key={id} value={id}>
                {name} ({id})
              </option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter by stock status"
            className={selectClass}
          >
            <option value="ALL">All stock statuses</option>
            <option value="AVAILABLE">Available (&gt; {LOW_STOCK_THRESHOLD})</option>
            <option value="LOW">Low stock (≤ {LOW_STOCK_THRESHOLD})</option>
          </select>
        </div>

        <div className="mt-5">
          {loading ? (
            <LoadingState variant="table" count={5} label="Loading inventory..." />
          ) : filtered.length === 0 ? (
            <EmptyState
              compact
              icon={Package}
              title="No matching inventory records"
              description={
                hasActiveFilters
                  ? 'Try adjusting your search or filter selections.'
                  : 'No inventory records have been seeded yet.'
              }
              action={
                hasActiveFilters && (
                  <Button variant="outline" size="sm" onClick={clearFilters}>
                    Reset filters
                  </Button>
                )
              }
            />
          ) : (
            <div className="overflow-x-auto rounded-xl border border-wl-border">
              <table className="w-full text-left text-sm">
                <thead className="bg-wl-bg-subtle text-xs font-semibold tracking-wider text-wl-text-muted uppercase">
                  <tr>
                    <th className="px-4 py-3">Item & Category</th>
                    <th className="px-4 py-3">Depot / Location</th>
                    <th className="px-4 py-3">Available</th>
                    <th className="px-4 py-3">Stock Status</th>
                    <th className="px-4 py-3">Updated</th>
                    <th className="px-4 py-3 text-right">Details</th>
                  </tr>
                </thead>

                <tbody className="divide-y divide-wl-border bg-white">
                  {filtered.map((item) => {
                    const meta = RESOURCE_META[item.resource_type]
                    const Icon = meta?.icon || Package
                    const qty = Number(item.quantity_available)

                    return (
                      <tr
                        key={item.inventory_id}
                        className="transition-colors hover:bg-wl-bg/70"
                      >
                        <td className="px-4 py-3.5">
                          <div className="flex items-center gap-3">
                            <div
                              className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${meta?.badgeTone || 'bg-slate-100 text-wl-navy'}`}
                            >
                              <Icon className="h-4 w-4" aria-hidden="true" />
                            </div>
                            <div>
                              <p className="font-semibold text-wl-navy">
                                {meta?.label || item.resource_type}
                              </p>
                              <p className="text-xs text-wl-text-subtle">
                                {item.inventory_id}
                              </p>
                            </div>
                          </div>
                        </td>

                        <td className="px-4 py-3.5">
                          <div className="flex items-center gap-1.5 font-medium text-wl-text">
                            <MapPin
                              className="h-3.5 w-3.5 text-wl-orange"
                              aria-hidden="true"
                            />
                            <span>{item.depot_name}</span>
                          </div>
                          <p className="mt-0.5 text-xs text-wl-text-subtle">
                            {item.depot_id}
                          </p>
                        </td>

                        <td className="px-4 py-3.5">
                          <span className="text-base font-bold text-wl-navy tabular-nums">
                            {qty}
                          </span>
                          <span className="ml-1 text-xs text-wl-text-subtle">
                            units
                          </span>
                        </td>

                        <td className="px-4 py-3.5">
                          <StockStatusBadge quantity={qty} />
                        </td>

                        <td className="px-4 py-3.5 text-xs text-wl-text-muted whitespace-nowrap">
                          {formatUpdated(item.updated_at)}
                        </td>

                        <td className="px-4 py-3.5 text-right">
                          <Button
                            variant="ghost"
                            size="sm"
                            icon={Eye}
                            onClick={() => openDetails(item)}
                          >
                            View
                          </Button>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </Card>

      {/* Item Details Modal */}
      <Modal
        open={Boolean(selectedItem)}
        onClose={() => setSelectedItem(null)}
        title={
          selectedItem
            ? `${RESOURCE_META[selectedItem.resource_type]?.label || selectedItem.resource_type} — ${selectedItem.depot_name}`
            : ''
        }
        description={
          selectedItem
            ? `Inventory record ${selectedItem.inventory_id} (${selectedItem.depot_id})`
            : ''
        }
        footer={
          <Button variant="outline" onClick={() => setSelectedItem(null)}>
            Close
          </Button>
        }
      >
        {detailLoading ? (
          <LoadingState label="Loading record details..." />
        ) : (
          <div className="space-y-4 text-sm">
            <ErrorAlert message={detailError} />

            {selectedItem && (
              <dl className="grid gap-3 rounded-xl border border-wl-border bg-wl-bg-subtle/60 p-4 sm:grid-cols-2">
                <div>
                  <dt className="text-xs font-medium text-wl-text-subtle">
                    Inventory ID
                  </dt>
                  <dd className="mt-0.5 font-semibold text-wl-navy">
                    {selectedItem.inventory_id}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-wl-text-subtle">
                    Category
                  </dt>
                  <dd className="mt-0.5 font-semibold text-wl-navy">
                    {RESOURCE_META[selectedItem.resource_type]?.label ||
                      selectedItem.resource_type}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-wl-text-subtle">
                    Depot
                  </dt>
                  <dd className="mt-0.5 font-medium text-wl-text">
                    {selectedItem.depot_name} ({selectedItem.depot_id})
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-wl-text-subtle">
                    Available Quantity
                  </dt>
                  <dd className="mt-0.5 font-bold text-wl-navy">
                    {selectedItem.quantity_available} units
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-wl-text-subtle">
                    Coordinates
                  </dt>
                  <dd className="mt-0.5 text-wl-text-muted">
                    {selectedItem.location
                      ? `${selectedItem.location.lat}, ${selectedItem.location.lng}`
                      : '—'}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-wl-text-subtle">
                    Version / Last Updated
                  </dt>
                  <dd className="mt-0.5 text-wl-text-muted">
                    v{selectedItem.version ?? 1} ·{' '}
                    {formatUpdated(selectedItem.updated_at)}
                  </dd>
                </div>
              </dl>
            )}
          </div>
        )}
      </Modal>
    </div>
  )
}
