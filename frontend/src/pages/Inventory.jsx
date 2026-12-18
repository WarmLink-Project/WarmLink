
import { useEffect, useState } from 'react'
import { api } from '../services'

const RESOURCE_NAMES = {
  BLANKETS: 'Blankets',
  WINTER_CLOTHES: 'Winter Clothes',
  FOOD: 'Food',
}

const RESOURCE_ICONS = {
  BLANKETS: '🛏️',
  WINTER_CLOTHES: '🧥',
  FOOD: '🍱',
}

export default function Inventory() {
  const [inventory, setInventory] = useState([])
  const [totals, setTotals] = useState({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [resource, setResource] = useState('ALL')

  async function loadInventory() {
    try {
      setLoading(true)
      setError('')
      const result = await api.inventory.list()
      setInventory(result.items || [])
      setTotals(result.totals || {})
    } catch (err) {
      setError(err.message || 'Unable to load inventory')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadInventory()
  }, [])

  const filtered = inventory.filter((item) => {
    const matchesSearch =
      item.depot_name.toLowerCase().includes(search.toLowerCase()) ||
      RESOURCE_NAMES[item.resource_type].toLowerCase().includes(search.toLowerCase())

    const matchesResource =
      resource === 'ALL' || item.resource_type === resource

    return matchesSearch && matchesResource
  })

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Inventory Management
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Monitor available resources across distribution centres.
          </p>
        </div>

        <button
          onClick={loadInventory}
          disabled={loading}
          className="rounded-lg bg-sky-700 px-4 py-2 text-sm font-medium text-white hover:bg-sky-800 disabled:opacity-50"
        >
          {loading ? 'Refreshing...' : 'Refresh inventory'}
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-red-700">
          {error}
          <button onClick={loadInventory} className="ml-3 underline">
            Retry
          </button>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {Object.entries(RESOURCE_NAMES).map(([type, name]) => (
          <div
            key={type}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
          >
            <div className="text-2xl">{RESOURCE_ICONS[type]}</div>
            <p className="mt-3 text-sm text-slate-500">{name}</p>
            <p className="mt-1 text-3xl font-bold text-slate-900">
              {loading ? '—' : totals[type] ?? 0}
            </p>
            <p className="mt-1 text-xs text-slate-400">
              Units available
            </p>
          </div>
        ))}
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-col gap-3 sm:flex-row">
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search depot or resource..."
            className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-sky-600"
          />

          <select
            value={resource}
            onChange={(e) => setResource(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="ALL">All resources</option>
            <option value="BLANKETS">Blankets</option>
            <option value="WINTER_CLOTHES">Winter clothes</option>
            <option value="FOOD">Food</option>
          </select>
        </div>

        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-100 text-slate-600">
              <tr>
                <th className="px-3 py-3">Depot</th>
                <th className="px-3 py-3">Resource</th>
                <th className="px-3 py-3">Available quantity</th>
                <th className="px-3 py-3">Stock status</th>
              </tr>
            </thead>

            <tbody>
              {!loading && filtered.map((item) => (
                <tr
                  key={item.inventory_id}
                  className="border-t border-slate-100"
                >
                  <td className="px-3 py-3 font-medium">
                    {item.depot_name}
                  </td>
                  <td className="px-3 py-3">
                    {RESOURCE_NAMES[item.resource_type]}
                  </td>
                  <td className="px-3 py-3 font-semibold">
                    {item.quantity_available}
                  </td>
                  <td className="px-3 py-3">
                    {item.quantity_available <= 10 ? (
                      <span className="rounded-full bg-red-100 px-2 py-1 text-xs text-red-700">
                        Low stock
                      </span>
                    ) : (
                      <span className="rounded-full bg-green-100 px-2 py-1 text-xs text-green-700">
                        Available
                      </span>
                    )}
                  </td>
                </tr>
              ))}

              {!loading && filtered.length === 0 && (
                <tr>
                  <td colSpan="4" className="px-3 py-8 text-center text-slate-500">
                    No inventory records found.
                  </td>
                </tr>
              )}

              {loading && (
                <tr>
                  <td colSpan="4" className="px-3 py-8 text-center text-slate-500">
                    Loading inventory...
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
