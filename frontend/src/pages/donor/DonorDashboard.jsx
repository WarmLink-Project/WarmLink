import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BarChart3,
  Boxes,
  CheckCircle2,
  Eye,
  HeartHandshake,
  Layers,
  MapPin,
  Plus,
  RefreshCw,
} from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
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

export default function DonorDashboard() {
  const { user } = useAuth()
  const [donations, setDonations] = useState([])
  const [inventoryTotals, setInventoryTotals] = useState({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selectedDonation, setSelectedDonation] = useState(null)

  const loadData = useCallback(async () => {
    const [donRes, invRes] = await Promise.all([
      api.donations.list(),
      api.inventory.list(),
    ])
    return {
      donations: donRes.items || [],
      totals: invRes.totals || {},
    }
  }, [])

  useEffect(() => {
    let active = true

    loadData()
      .then((res) => {
        if (!active) return
        setDonations(res.donations)
        setInventoryTotals(res.totals)
        setError('')
      })
      .catch((err) => {
        if (!active) return
        setError(err.message || 'Unable to load donor overview')
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [loadData])

  async function refresh() {
    setLoading(true)
    setError('')
    try {
      const res = await loadData()
      setDonations(res.donations)
      setInventoryTotals(res.totals)
    } catch (err) {
      setError(err.message || 'Unable to load donor overview')
    } finally {
      setLoading(false)
    }
  }

  const stats = useMemo(() => {
    const totalUnits = donations.reduce(
      (sum, d) =>
        sum +
        (d.items || []).reduce((acc, item) => acc + Number(item.quantity || 0), 0),
      0,
    )
    const depotsSupported = new Set(donations.map((d) => d.depot_id)).size
    const publicStock = Object.values(inventoryTotals).reduce(
      (sum, v) => sum + Number(v || 0),
      0,
    )

    return {
      totalUnits,
      totalDonations: donations.length,
      depotsSupported,
      publicStock,
    }
  }, [donations, inventoryTotals])

  const categoryTotals = useMemo(() => {
    const counts = {
      [RESOURCE_TYPE.BLANKETS]: 0,
      [RESOURCE_TYPE.WINTER_CLOTHES]: 0,
      [RESOURCE_TYPE.FOOD]: 0,
    }
    donations.forEach((d) => {
      ;(d.items || []).forEach((item) => {
        if (Object.prototype.hasOwnProperty.call(counts, item.resource_type)) {
          counts[item.resource_type] += Number(item.quantity || 0)
        }
      })
    })
    return counts
  }, [donations])

  const recentDonations = useMemo(
    () =>
      [...donations]
        .sort((a, b) => new Date(b.created_at) - new Date(a.created_at))
        .slice(0, 3),
    [donations],
  )

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Donor Workspace"
        title={`Welcome back, ${user.name}!`}
        description="Your generosity keeps regional relief depots stocked with blankets, winter clothes, and essential food."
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

      {/* Summary KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Essentials Donated"
          value={loading ? '—' : stats.totalUnits}
          hint="Total units contributed"
          icon={Boxes}
          tone="orange"
          loading={loading}
        />
        <StatCard
          label="Total Donations"
          value={loading ? '—' : stats.totalDonations}
          hint="Received by depots"
          icon={HeartHandshake}
          tone="navy"
          loading={loading}
        />
        <StatCard
          label="Depots Supported"
          value={loading ? '—' : stats.depotsSupported}
          hint="Active relief hubs"
          icon={MapPin}
          tone="success"
          loading={loading}
        />
        <StatCard
          label="Depot Stock Available"
          value={loading ? '—' : stats.publicStock}
          hint="Current public inventory"
          icon={Layers}
          tone="navy"
          loading={loading}
        />
      </div>

      {/* Personal Contribution Summary + Quick Actions */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-8">
          <Card
            title="Your Contribution Summary"
            subtitle="Breakdown of essentials contributed by your account."
            action={
              <Link to="/impact">
                <Button variant="ghost" size="sm" iconRight={ArrowRight}>
                  View impact
                </Button>
              </Link>
            }
          >
            {loading ? (
              <LoadingState
                variant="cards"
                count={3}
                label="Loading contribution summary..."
              />
            ) : (
              <div className="grid gap-4 sm:grid-cols-3">
                {Object.entries(RESOURCE_LABELS).map(([type, label]) => (
                  <div
                    key={type}
                    className="rounded-xl border border-wl-border bg-wl-bg-subtle/60 p-4"
                  >
                    <p className="text-xs font-medium text-wl-text-muted">
                      {label}
                    </p>
                    <p className="mt-1.5 text-2xl font-bold text-wl-navy tabular-nums">
                      {categoryTotals[type] ?? 0}
                    </p>
                    <p className="mt-1 text-xs text-wl-text-subtle">
                      Depot stock: {inventoryTotals[type] ?? 0}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>

        <div className="lg:col-span-4">
          <Card
            title="Quick Actions"
            subtitle="Contribute or track your donations."
            className="h-full"
          >
            <div className="space-y-3">
              <Link to="/donations/new" className="block">
                <Button variant="accent" size="md" fullWidth icon={Plus}>
                  Donate Essentials
                </Button>
              </Link>
              <Link to="/donations" className="block">
                <Button
                  variant="outline"
                  size="md"
                  fullWidth
                  icon={CheckCircle2}
                >
                  View My Donations
                </Button>
              </Link>
              <Link to="/impact" className="block">
                <Button
                  variant="secondary"
                  size="md"
                  fullWidth
                  icon={BarChart3}
                >
                  Donation Impact
                </Button>
              </Link>
            </div>
          </Card>
        </div>
      </div>

      {/* Recent Donations */}
      <Card
        title="Recent Donations"
        subtitle="Your latest contributions received by regional depots."
        action={
          <Link to="/donations">
            <Button variant="ghost" size="sm" iconRight={ArrowRight}>
              View all ({donations.length})
            </Button>
          </Link>
        }
      >
        {loading ? (
          <LoadingState
            variant="table"
            count={3}
            label="Loading recent donations..."
          />
        ) : recentDonations.length === 0 ? (
          <EmptyState
            compact
            icon={HeartHandshake}
            title="No donations yet"
            description="Submit your first winter-relief donation to help replenish local depots."
            action={
              <Link to="/donations/new">
                <Button variant="accent" size="sm" icon={Plus}>
                  Donate Essentials
                </Button>
              </Link>
            }
          />
        ) : (
          <div className="overflow-x-auto rounded-xl border border-wl-border">
            <table className="w-full text-left text-sm">
              <thead className="bg-wl-bg-subtle text-xs font-semibold tracking-wider text-wl-text-muted uppercase">
                <tr>
                  <th className="px-4 py-3">Donation ID</th>
                  <th className="px-4 py-3">Essentials</th>
                  <th className="px-4 py-3">Depot</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-wl-border bg-white">
                {recentDonations.map((d) => (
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
      </Card>

      <DonationDetailsModal
        donation={selectedDonation}
        onClose={() => setSelectedDonation(null)}
      />
    </div>
  )
}
