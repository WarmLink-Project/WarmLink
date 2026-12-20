import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Boxes,
  CheckCircle2,
  Eye,
  HeartHandshake,
  MapPin,
  Plus,
  RefreshCw,
  Search,
} from 'lucide-react'
import { api } from '../../services'
import { RESOURCE_TYPE } from '../../constants/enums'
import DonationDetailsModal from './DonationDetailsModal'
import {
  Button,
  Card,
  EmptyState,
  ErrorAlert,
  LoadingState,
  PageHeader,
  StatCard,
  StatusBadge,
} from '../../components'

const RESOURCE_LABELS = {
  [RESOURCE_TYPE.BLANKETS]: 'Blankets',
  [RESOURCE_TYPE.WINTER_CLOTHES]: 'Winter Clothes',
  [RESOURCE_TYPE.FOOD]: 'Food',
}

const DEPOT_NAMES = {
  'DEP-0001': 'Connaught Place',
  'DEP-0002': 'Rohini',
  'DEP-0003': 'Dwarka',
}

function formatItems(items = []) {
  return items
    .map(
      (i) =>
        `${i.quantity} ${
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

export default function MyDonations() {
  const [donations, setDonations] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [search, setSearch] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('ALL')
  const [depotFilter, setDepotFilter] = useState('ALL')
  const [sortOrder, setSortOrder] = useState('NEWEST')

  const [selectedDonation, setSelectedDonation] = useState(null)

  const loadDonations = useCallback(async () => {
    const data = await api.donations.list()
    return data.items || []
  }, [])

  useEffect(() => {
    let active = true

    loadDonations()
      .then((items) => {
        if (!active) return
        setDonations(items)
        setError('')
      })
      .catch((err) => {
        if (!active) return
        setError(err.message || 'Unable to load your donations')
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [loadDonations])

  async function refresh() {
    setLoading(true)
    setError('')
    try {
      const items = await loadDonations()
      setDonations(items)
    } catch (err) {
      setError(err.message || 'Unable to load your donations')
    } finally {
      setLoading(false)
    }
  }

  const stats = useMemo(() => {
    const totalItems = donations.reduce(
      (sum, d) =>
        sum +
        (d.items || []).reduce((acc, item) => acc + Number(item.quantity || 0), 0),
      0,
    )
    const depots = new Set(donations.map((d) => d.depot_id)).size
    return {
      totalDonations: donations.length,
      totalItems,
      received: donations.length,
      depots,
    }
  }, [donations])

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()

    const list = donations.filter((d) => {
      const depotName = (DEPOT_NAMES[d.depot_id] || d.depot_id).toLowerCase()
      const itemsText = formatItems(d.items).toLowerCase()

      const matchesSearch =
        !q ||
        d.donation_id.toLowerCase().includes(q) ||
        depotName.includes(q) ||
        itemsText.includes(q) ||
        (d.note || '').toLowerCase().includes(q)

      const matchesCategory =
        categoryFilter === 'ALL' ||
        (d.items || []).some((i) => i.resource_type === categoryFilter)

      const matchesDepot = depotFilter === 'ALL' || d.depot_id === depotFilter

      return matchesSearch && matchesCategory && matchesDepot
    })

    return list.sort((a, b) => {
      const diff = new Date(b.created_at) - new Date(a.created_at)
      return sortOrder === 'NEWEST' ? diff : -diff
    })
  }, [donations, search, categoryFilter, depotFilter, sortOrder])

  const hasFilters =
    Boolean(search.trim()) ||
    categoryFilter !== 'ALL' ||
    depotFilter !== 'ALL'

  function clearFilters() {
    setSearch('')
    setCategoryFilter('ALL')
    setDepotFilter('ALL')
  }

  const selectClass =
    'rounded-xl border border-wl-border-strong bg-white px-3.5 py-2 text-sm text-wl-text focus:border-wl-navy focus:outline-none'

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Donor Workspace"
        title="My Donations"
        description="Review all winter-relief contributions submitted from your account."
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
            <Link to="/donations/new">
              <Button variant="accent" size="md" icon={Plus}>
                Donate Essentials
              </Button>
            </Link>
          </>
        }
      />

      <ErrorAlert message={error} onRetry={refresh} />

      {/* A. Summary cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Total Donations"
          value={loading ? '—' : stats.totalDonations}
          icon={HeartHandshake}
          tone="navy"
          loading={loading}
        />
        <StatCard
          label="Total Items Donated"
          value={loading ? '—' : stats.totalItems}
          icon={Boxes}
          tone="orange"
          loading={loading}
        />
        <StatCard
          label="Received Donations"
          value={loading ? '—' : stats.received}
          hint="Credited to depot stock"
          icon={CheckCircle2}
          tone="success"
          loading={loading}
        />
        <StatCard
          label="Depots Supported"
          value={loading ? '—' : stats.depots}
          icon={MapPin}
          tone="navy"
          loading={loading}
        />
      </div>

      {/* B. Search & Filters + C. Donations List */}
      <Card
        title="Contribution History"
        subtitle={`${filtered.length} of ${donations.length} donations shown`}
        action={
          hasFilters && (
            <Button variant="ghost" size="sm" onClick={clearFilters}>
              Clear filters
            </Button>
          )
        }
      >
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="relative">
            <Search
              className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-wl-text-subtle"
              aria-hidden="true"
            />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search ID, item, depot..."
              aria-label="Search donations"
              className="w-full rounded-xl border border-wl-border-strong bg-white py-2 pr-3 pl-9 text-sm text-wl-text focus:border-wl-navy focus:outline-none"
            />
          </div>

          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            aria-label="Filter by category"
            className={selectClass}
          >
            <option value="ALL">All categories</option>
            {Object.entries(RESOURCE_LABELS).map(([val, label]) => (
              <option key={val} value={val}>
                {label}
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
            {Object.entries(DEPOT_NAMES).map(([id, name]) => (
              <option key={id} value={id}>
                {name} ({id})
              </option>
            ))}
          </select>

          <select
            value={sortOrder}
            onChange={(e) => setSortOrder(e.target.value)}
            aria-label="Sort by date"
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
              count={4}
              label="Loading your donations..."
            />
          ) : filtered.length === 0 ? (
            <EmptyState
              compact
              icon={HeartHandshake}
              title={
                hasFilters
                  ? 'No matching donations found'
                  : 'No donations submitted yet'
              }
              description={
                hasFilters
                  ? 'Try adjusting your search or filter selections.'
                  : 'Contribute blankets, winter clothes, or food to support local relief depots.'
              }
              action={
                hasFilters ? (
                  <Button variant="outline" size="sm" onClick={clearFilters}>
                    Reset filters
                  </Button>
                ) : (
                  <Link to="/donations/new">
                    <Button variant="accent" size="sm" icon={Plus}>
                      Donate Essentials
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
                    <th className="px-4 py-3">Donation ID</th>
                    <th className="px-4 py-3">Essentials & Quantity</th>
                    <th className="px-4 py-3">Depot</th>
                    <th className="px-4 py-3">Submitted</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>

                <tbody className="divide-y divide-wl-border bg-white">
                  {filtered.map((d) => (
                    <tr
                      key={d.donation_id}
                      className="transition-colors hover:bg-wl-bg/70"
                    >
                      <td className="px-4 py-3.5 font-semibold text-wl-navy whitespace-nowrap">
                        {d.donation_id}
                      </td>
                      <td className="px-4 py-3.5 text-wl-text">
                        {formatItems(d.items)}
                      </td>
                      <td className="px-4 py-3.5 text-wl-text-muted whitespace-nowrap">
                        {DEPOT_NAMES[d.depot_id] || d.depot_id}
                      </td>
                      <td className="px-4 py-3.5 text-xs text-wl-text-muted whitespace-nowrap">
                        {formatDate(d.created_at)}
                      </td>
                      <td className="px-4 py-3.5">
                        <StatusBadge status={d.status} />
                      </td>
                      <td className="px-4 py-3.5 text-right">
                        <Button
                          variant="ghost"
                          size="sm"
                          icon={Eye}
                          onClick={() => setSelectedDonation(d)}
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

      <DonationDetailsModal
        donation={selectedDonation}
        onClose={() => setSelectedDonation(null)}
      />
    </div>
  )
}
