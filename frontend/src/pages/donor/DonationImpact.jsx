import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import {
  Boxes,
  HeartHandshake,
  Layers,
  MapPin,
  Plus,
  RefreshCw,
} from 'lucide-react'
import { api } from '../../services'
import { RESOURCE_TYPE } from '../../constants/enums'
import {
  Button,
  Card,
  EmptyState,
  ErrorAlert,
  LoadingState,
  PageHeader,
  StatCard,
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

export default function DonationImpact() {
  const [donations, setDonations] = useState([])
  const [inventoryTotals, setInventoryTotals] = useState({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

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
        setError(err.message || 'Unable to load donation impact')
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
      setError(err.message || 'Unable to load donation impact')
    } finally {
      setLoading(false)
    }
  }

  const categoryData = useMemo(() => {
    const totals = {
      [RESOURCE_TYPE.BLANKETS]: 0,
      [RESOURCE_TYPE.WINTER_CLOTHES]: 0,
      [RESOURCE_TYPE.FOOD]: 0,
    }
    donations.forEach((d) => {
      ;(d.items || []).forEach((item) => {
        if (Object.prototype.hasOwnProperty.call(totals, item.resource_type)) {
          totals[item.resource_type] += Number(item.quantity || 0)
        }
      })
    })
    return Object.entries(totals).map(([type, donated]) => ({
      name: RESOURCE_LABELS[type],
      donated,
      depotStock: Number(inventoryTotals[type] ?? 0),
    }))
  }, [donations, inventoryTotals])

  const depotBreakdown = useMemo(() => {
    const map = new Map()
    donations.forEach((d) => {
      const qty = (d.items || []).reduce(
        (sum, i) => sum + Number(i.quantity || 0),
        0,
      )
      const prev = map.get(d.depot_id) || { count: 0, units: 0 }
      map.set(d.depot_id, {
        count: prev.count + 1,
        units: prev.units + qty,
      })
    })
    return Array.from(map.entries()).map(([depotId, info]) => ({
      depotId,
      name: DEPOT_NAMES[depotId] || depotId,
      ...info,
    }))
  }, [donations])

  const totalDonatedUnits = useMemo(
    () => categoryData.reduce((sum, r) => sum + r.donated, 0),
    [categoryData],
  )

  const totalPublicStock = useMemo(
    () =>
      Object.values(inventoryTotals).reduce((sum, v) => sum + Number(v || 0), 0),
    [inventoryTotals],
  )

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Donor Workspace"
        title="Donation Impact"
        description="Track your category-wise contributions alongside current regional depot stock levels."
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

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Total Items Contributed"
          value={loading ? '—' : totalDonatedUnits}
          icon={Boxes}
          tone="orange"
          loading={loading}
        />
        <StatCard
          label="Total Donations"
          value={loading ? '—' : donations.length}
          icon={HeartHandshake}
          tone="navy"
          loading={loading}
        />
        <StatCard
          label="Depots Supported"
          value={loading ? '—' : depotBreakdown.length}
          icon={MapPin}
          tone="success"
          loading={loading}
        />
        <StatCard
          label="Current Depot Stock"
          value={loading ? '—' : totalPublicStock}
          hint="Total units across all depots"
          icon={Layers}
          tone="navy"
          loading={loading}
        />
      </div>

      {loading ? (
        <LoadingState variant="cards" count={2} label="Loading impact data..." />
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="lg:col-span-7">
            <Card
              title="Category-wise Contribution"
              subtitle="Units you have donated per winter-relief category."
            >
              {totalDonatedUnits === 0 ? (
                <EmptyState
                  compact
                  icon={HeartHandshake}
                  title="No contributions recorded yet"
                  description="Once you submit a donation, your category-wise impact chart will appear here."
                  action={
                    <Link to="/donations/new">
                      <Button variant="accent" size="sm" icon={Plus}>
                        Donate Essentials
                      </Button>
                    </Link>
                  }
                />
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={categoryData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis dataKey="name" fontSize={12} />
                      <YAxis allowDecimals={false} fontSize={12} />
                      <Tooltip />
                      <Bar
                        dataKey="donated"
                        name="Your Donated Units"
                        fill="#F26B1D"
                        radius={[6, 6, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>
          </div>

          <div className="lg:col-span-5">
            <Card
              title="Contributions by Depot"
              subtitle="Where your supplies were received."
              className="h-full"
            >
              {depotBreakdown.length === 0 ? (
                <EmptyState
                  compact
                  icon={MapPin}
                  title="No depot contributions yet"
                  description="Select a depot on the Donate Essentials page to contribute."
                />
              ) : (
                <div className="divide-y divide-wl-border rounded-xl border border-wl-border">
                  {depotBreakdown.map((d) => (
                    <div
                      key={d.depotId}
                      className="flex items-center justify-between px-4 py-3 text-sm"
                    >
                      <div>
                        <p className="font-semibold text-wl-navy">{d.name}</p>
                        <p className="text-xs text-wl-text-subtle">
                          {d.depotId} · {d.count}{' '}
                          {d.count === 1 ? 'donation' : 'donations'}
                        </p>
                      </div>
                      <span className="font-bold text-wl-orange tabular-nums">
                        {d.units} units
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>
        </div>
      )}
    </div>
  )
}
