import { useEffect, useState } from 'react'
import { api } from '../services'

const RESOURCE_NAMES = {
  BLANKETS: 'Blankets',
  WINTER_CLOTHES: 'Winter Clothes',
  FOOD: 'Food',
}

export default function Allocation() {
  const [plan, setPlan] = useState(null)
  const [loading, setLoading] = useState(false)
  const [committing, setCommitting] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [history, setHistory] = useState([])

  async function loadHistory() {
    try {
      const result = await api.allocations.list()
      setHistory(result.items || [])
    } catch (err) {
      setError(err.message || 'Unable to load allocation history')
    }
  }

  useEffect(() => {
    loadHistory()
  }, [])

  async function simulateAllocation() {
    try {
      setLoading(true)
      setError('')
      setSuccess('')
      setPlan(null)

      const result = await api.allocations.simulate({})
      setPlan(result)
    } catch (err) {
      setError(err.message || 'Allocation simulation failed')
    } finally {
      setLoading(false)
    }
  }

  async function commitAllocation() {
    if (!plan?.allocations?.length) {
      setError('There are no allocation lines to commit.')
      return
    }

    try {
      setCommitting(true)
      setError('')
      setSuccess('')

      const result = await api.allocations.commit({
        solver_used: plan.solver_used,
        fallback_used: plan.fallback_used,
        lines: plan.allocations.map((line) => ({
          request_id: line.request_id,
          resource_type: line.resource_type,
          inventory_id: line.inventory_id,
          quantity: line.quantity,
        })),
      })

      setSuccess(`Allocation ${result.allocation_id} committed successfully.`)
      setPlan(null)
      await loadHistory()
    } catch (err) {
      setError(err.message || 'Unable to commit allocation')
    } finally {
      setCommitting(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">
          Allocation Management
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          Simulate and distribute available resources to approved relief requests.
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="text-lg font-semibold text-slate-900">
          Resource allocation
        </h2>

        <p className="mt-1 text-sm text-slate-500">
          Run the allocation engine to create a proposed distribution plan.
        </p>

        <button
          onClick={simulateAllocation}
          disabled={loading || committing}
          className="mt-4 rounded-lg bg-sky-700 px-5 py-2.5 text-sm font-medium text-white hover:bg-sky-800 disabled:opacity-50"
        >
          {loading ? 'Simulating...' : 'Simulate allocation'}
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      {success && (
        <div className="rounded-lg border border-green-200 bg-green-50 p-4 text-sm text-green-700">
          {success}
        </div>
      )}

      {plan && (
        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-semibold">Proposed allocation</h2>
              <p className="text-sm text-slate-500">
                Solver: {plan.solver_used}
                {plan.fallback_used ? ' (Fallback used)' : ''}
              </p>
            </div>

            <span className="rounded-full bg-sky-100 px-3 py-1 text-xs font-medium text-sky-700">
              Preview only
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-100">
                <tr>
                  <th className="px-3 py-3">Request</th>
                  <th className="px-3 py-3">Resource</th>
                  <th className="px-3 py-3">Inventory ID</th>
                  <th className="px-3 py-3">Quantity</th>
                </tr>
              </thead>

              <tbody>
                {plan.allocations.map((line, index) => (
                  <tr key={`${line.request_id}-${line.inventory_id}-${index}`} className="border-t">
                    <td className="px-3 py-3">{line.request_id}</td>
                    <td className="px-3 py-3">
                      {RESOURCE_NAMES[line.resource_type]}
                    </td>
                    <td className="px-3 py-3">{line.inventory_id}</td>
                    <td className="px-3 py-3 font-semibold">{line.quantity}</td>
                  </tr>
                ))}

                {plan.allocations.length === 0 && (
                  <tr>
                    <td colSpan="4" className="px-3 py-6 text-center text-slate-500">
                      No resources can currently be allocated.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          <h3 className="font-semibold text-slate-900">Unmet demand</h3>

          {plan.unmet.length === 0 ? (
            <p className="text-sm text-green-700">
              All eligible demand can be fulfilled by this plan.
            </p>
          ) : (
            <div className="space-y-2">
              {plan.unmet.map((item, index) => (
                <p key={index} className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800">
                  {item.request_id} — {RESOURCE_NAMES[item.resource_type]}: {item.quantity} units unmet
                </p>
              ))}
            </div>
          )}

          <button
            onClick={commitAllocation}
            disabled={committing || !plan.allocations.length}
            className="rounded-lg bg-green-700 px-5 py-2.5 text-sm font-medium text-white hover:bg-green-800 disabled:opacity-50"
          >
            {committing ? 'Committing...' : 'Commit allocation'}
          </button>
        </div>
      )}

      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">Allocation history</h2>
          <button
            onClick={loadHistory}
            className="text-sm font-medium text-sky-700 hover:underline"
          >
            Refresh
          </button>
        </div>

        {history.length === 0 ? (
          <p className="mt-4 text-sm text-slate-500">
            No allocations committed yet.
          </p>
        ) : (
          <div className="mt-4 space-y-3">
            {history.map((item) => (
              <div key={item.allocation_id} className="rounded-lg border border-slate-200 p-3">
                <p className="font-medium">{item.allocation_id}</p>
                <p className="mt-1 text-sm text-slate-500">
                  {item.lines.length} allocation lines · {item.status}
                </p>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
