import { useCallback, useEffect, useState } from 'react'
import { RequestsMap } from '../maps'
import { api } from '../services'

export default function MapView() {
  const [markers, setMarkers] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [selected, setSelected] = useState(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      setMarkers((await api.map.markers()).markers)
    } catch (err) {
      setError(err.message || 'Could not load the map')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Relief map</h1>
          <p className="mt-1 text-sm text-slate-500">Requests, depots and deliveries. Use the chips to filter.</p>
        </div>
        <button onClick={load} disabled={loading} className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium hover:bg-slate-50 disabled:opacity-50">
          {loading ? 'Refreshing...' : 'Refresh'}
        </button>
      </div>
      <RequestsMap markers={markers} loading={loading} error={error} onSelect={setSelected} height="520px" />
      {selected && (
        <p className="text-sm text-slate-600">
          Selected: <strong>{selected.ref_id}</strong> · {selected.label}
        </p>
      )}
    </div>
  )
}
