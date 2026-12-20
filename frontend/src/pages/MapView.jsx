import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  Building2,
  ClipboardList,
  MapPin,
  RefreshCw,
  Truck,
} from 'lucide-react'
import { RequestsMap } from '../maps'
import { api } from '../services'
import { useAuth } from '../context/AuthContext'
import { ROLE } from '../constants/enums'
import {
  Button,
  Card,
  PageHeader,
  SeverityBadge,
  StatCard,
  StatusBadge,
} from '../components'

export default function MapView() {
  const { user } = useAuth()
  const isNgo = user?.role === ROLE.NGO

  const [markers, setMarkers] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [selected, setSelected] = useState(null)

  const loadMarkers = useCallback(async () => {
    const res = await api.map.markers()
    return res.markers || []
  }, [])

  useEffect(() => {
    let active = true

    loadMarkers()
      .then((list) => {
        if (!active) return
        setMarkers(list)
        setError(null)
      })
      .catch((err) => {
        if (!active) return
        setError(err.message || 'Could not load the map')
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [loadMarkers])

  async function refresh() {
    setLoading(true)
    setError(null)
    try {
      setMarkers(await loadMarkers())
    } catch (err) {
      setError(err.message || 'Could not load the map')
    } finally {
      setLoading(false)
    }
  }

  const counts = useMemo(() => {
    const requests = markers.filter((m) => m.kind === 'REQUEST').length
    const depots = markers.filter((m) => m.kind === 'DEPOT').length
    const deliveries = markers.filter((m) => m.kind === 'DELIVERY').length
    return { requests, depots, deliveries }
  }, [markers])

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Live Operations"
        title="Live Relief Map"
        description="Track relief requests, regional depots, and active deliveries using the filter chips below."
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

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard
          label="Requests on Map"
          value={loading ? '—' : counts.requests}
          icon={ClipboardList}
          tone="orange"
          loading={loading}
        />
        <StatCard
          label="Relief Depots"
          value={loading ? '—' : counts.depots}
          icon={Building2}
          tone="navy"
          loading={loading}
        />
        <StatCard
          label="Active Deliveries"
          value={loading ? '—' : counts.deliveries}
          icon={Truck}
          tone="success"
          loading={loading}
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-8">
          <Card padding="sm">
            <RequestsMap
              markers={markers}
              loading={loading}
              error={error}
              onSelect={setSelected}
              height="520px"
            />
          </Card>
        </div>

        <div className="space-y-4 lg:col-span-4">
          <Card
            title="Selected Location"
            subtitle="Click any marker on the map to inspect details."
          >
            {!selected ? (
              <p className="text-sm text-wl-text-muted">
                No marker selected yet.
              </p>
            ) : (
              <div className="space-y-3 text-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-bold text-wl-navy">
                    {selected.ref_id || selected.marker_id}
                  </span>
                  {selected.severity && (
                    <SeverityBadge severity={selected.severity} />
                  )}
                  {selected.status && <StatusBadge status={selected.status} />}
                </div>

                <p className="text-wl-text">{selected.label}</p>

                <p className="inline-flex items-center gap-1.5 text-xs text-wl-text-subtle">
                  <MapPin
                    className="h-3.5 w-3.5 text-wl-orange"
                    aria-hidden="true"
                  />
                  {selected.lat}, {selected.lng}
                </p>

                {isNgo && selected.kind === 'REQUEST' && (
                  <Link to="/ngo/requests" className="block pt-1">
                    <Button
                      variant="outline"
                      size="sm"
                      fullWidth
                      iconRight={ArrowRight}
                    >
                      Open Requests Management
                    </Button>
                  </Link>
                )}

                {isNgo && selected.kind === 'DELIVERY' && (
                  <Link to="/delivery-management" className="block pt-1">
                    <Button
                      variant="outline"
                      size="sm"
                      fullWidth
                      iconRight={ArrowRight}
                    >
                      Open Delivery Management
                    </Button>
                  </Link>
                )}
              </div>
            )}
          </Card>

          <Card title="Map Legend" padding="sm">
            <ul className="space-y-2 text-xs text-wl-text-muted">
              <li className="flex items-center justify-between">
                <span>Requests</span>
                <span className="font-medium text-wl-navy">
                  Circle markers (by severity)
                </span>
              </li>
              <li className="flex items-center justify-between">
                <span>Regional Depots</span>
                <span className="font-medium text-wl-navy">Square markers</span>
              </li>
              <li className="flex items-center justify-between">
                <span>Deliveries</span>
                <span className="font-medium text-wl-navy">Pin markers</span>
              </li>
            </ul>
          </Card>
        </div>
      </div>
    </div>
  )
}
