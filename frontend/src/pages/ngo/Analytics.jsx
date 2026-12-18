import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import {
  CheckCircle2,
  ClipboardList,
  RefreshCw,
  Truck,
  Users,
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

const LABEL = {
  [RESOURCE_TYPE.BLANKETS]: 'Blankets',
  [RESOURCE_TYPE.WINTER_CLOTHES]: 'Winter Clothes',
  [RESOURCE_TYPE.FOOD]: 'Food',
}

const STATUS_LABEL = (s) =>
  s
    .replaceAll('_', ' ')
    .toLowerCase()
    .replace(/^./, (c) => c.toUpperCase())

export default function Analytics() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const fetchAnalytics = useCallback(async () => {
    const [summary, resources, inventory] = await Promise.all([
      api.analytics.summary(),
      api.analytics.resources(),
      api.inventory.list(),
    ])
    return {
      summary,
      resources: resources.resources || [],
      inventory: inventory.items || [],
    }
  }, [])

  useEffect(() => {
    let active = true

    fetchAnalytics()
      .then((res) => {
        if (!active) return
        setData(res)
        setError('')
      })
      .catch((err) => {
        if (!active) return
        setError(err.message || 'Could not load analytics')
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [fetchAnalytics])

  async function refresh() {
    setLoading(true)
    setError('')
    try {
      setData(await fetchAnalytics())
    } catch (err) {
      setError(err.message || 'Could not load analytics')
    } finally {
      setLoading(false)
    }
  }

  const s = data?.summary

  const byStatus = useMemo(
    () =>
      s
        ? Object.entries(s.requests.by_status || {}).map(([k, v]) => ({
            name: STATUS_LABEL(k),
            count: v,
          }))
        : [],
    [s],
  )

  const bySeverity = useMemo(
    () =>
      s
        ? ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'].map((k) => ({
            name: STATUS_LABEL(k),
            count: s.requests.by_severity?.[k] || 0,
          }))
        : [],
    [s],
  )

  const stock = useMemo(
    () =>
      (data?.resources || []).map((r) => ({
        ...r,
        name: LABEL[r.resource_type] || r.resource_type,
      })),
    [data],
  )

  const depotStock = useMemo(() => {
    const byDepot = new Map()
    ;(data?.inventory || []).forEach((item) => {
      const name = item.depot_name || item.depot_id
      if (!byDepot.has(name)) {
        byDepot.set(name, { name, blankets: 0, clothes: 0, food: 0 })
      }
      const row = byDepot.get(name)
      if (item.resource_type === RESOURCE_TYPE.BLANKETS) {
        row.blankets += Number(item.quantity_available || 0)
      } else if (item.resource_type === RESOURCE_TYPE.WINTER_CLOTHES) {
        row.clothes += Number(item.quantity_available || 0)
      } else if (item.resource_type === RESOURCE_TYPE.FOOD) {
        row.food += Number(item.quantity_available || 0)
      }
    })
    return Array.from(byDepot.values())
  }, [data])

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="NGO Command Centre"
        title="Operational Analytics"
        description="Real-time overview of relief requests, stock distribution, and delivery fulfilment."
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

      {loading && !data ? (
        <LoadingState variant="cards" count={4} label="Loading analytics..." />
      ) : (
        s && (
          <>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard
                label="Total Requests"
                value={s.requests.total}
                icon={ClipboardList}
                tone="navy"
              />
              <StatCard
                label="People in Requests"
                value={s.beneficiaries_total}
                icon={Users}
                tone="orange"
              />
              <StatCard
                label="Deliveries"
                value={s.deliveries.total}
                hint={`${s.deliveries.by_status?.DELIVERED || 0} delivered`}
                icon={Truck}
                tone="navy"
              />
              <StatCard
                label="Fulfilment Rate"
                value={`${Math.round(s.fulfillment_rate * 100)}%`}
                hint="Delivered out of requested items"
                icon={CheckCircle2}
                tone="success"
              />
            </div>

            <div className="grid gap-6 lg:grid-cols-2">
              <Card title="Requests by Status">
                {!byStatus.length ? (
                  <EmptyState compact title="No request status data yet" />
                ) : (
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={byStatus}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                        <XAxis dataKey="name" fontSize={11} interval={0} />
                        <YAxis allowDecimals={false} fontSize={11} />
                        <Tooltip />
                        <Bar
                          dataKey="count"
                          name="Requests"
                          fill="#0B2545"
                          radius={[6, 6, 0, 0]}
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </Card>

              <Card title="Requests by Severity">
                {!s.requests.total ? (
                  <EmptyState compact title="No severity data yet" />
                ) : (
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={bySeverity}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                        <XAxis dataKey="name" fontSize={11} />
                        <YAxis allowDecimals={false} fontSize={11} />
                        <Tooltip />
                        <Bar
                          dataKey="count"
                          name="Requests"
                          fill="#F26B1D"
                          radius={[6, 6, 0, 0]}
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </Card>
            </div>

            <div className="grid gap-6 lg:grid-cols-2">
              <Card title="Category-wise Resource Distribution">
                {!stock.length ? (
                  <EmptyState compact title="No resource data yet" />
                ) : (
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={stock}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                        <XAxis dataKey="name" fontSize={11} />
                        <YAxis allowDecimals={false} fontSize={11} />
                        <Tooltip />
                        <Legend />
                        <Bar
                          dataKey="available"
                          name="In stock"
                          fill="#15803D"
                          radius={[4, 4, 0, 0]}
                        />
                        <Bar
                          dataKey="requested"
                          name="Requested"
                          fill="#0B2545"
                          radius={[4, 4, 0, 0]}
                        />
                        <Bar
                          dataKey="allocated"
                          name="Allocated"
                          fill="#F26B1D"
                          radius={[4, 4, 0, 0]}
                        />
                        <Bar
                          dataKey="delivered"
                          name="Delivered"
                          fill="#64748B"
                          radius={[4, 4, 0, 0]}
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </Card>

              <Card title="Depot Stock Breakdown">
                {!depotStock.length ? (
                  <EmptyState compact title="No depot stock data yet" />
                ) : (
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={depotStock}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                        <XAxis dataKey="name" fontSize={11} />
                        <YAxis allowDecimals={false} fontSize={11} />
                        <Tooltip />
                        <Legend />
                        <Bar
                          dataKey="blankets"
                          name="Blankets"
                          fill="#0B2545"
                          radius={[4, 4, 0, 0]}
                        />
                        <Bar
                          dataKey="clothes"
                          name="Winter Clothes"
                          fill="#F26B1D"
                          radius={[4, 4, 0, 0]}
                        />
                        <Bar
                          dataKey="food"
                          name="Food"
                          fill="#15803D"
                          radius={[4, 4, 0, 0]}
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </Card>
            </div>
          </>
        )
      )}
    </div>
  )
}
