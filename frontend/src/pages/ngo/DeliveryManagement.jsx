
import { useCallback, useEffect, useMemo, useState } from 'react'
import { api } from '../../services'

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
  BLANKETS: 'Blankets',
  WINTER_CLOTHES: 'Winter Clothes',
  FOOD: 'Food',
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

  const loadData = useCallback(async () => {
    setLoading(true)
    setError('')

    try {
      const [allocationResult, deliveryResult] = await Promise.all([
        api.allocations.list(),
        api.deliveries.list(),
      ])

      setAllocations(allocationResult.items || [])
      setDeliveries(deliveryResult.items || [])
    } catch (err) {
      setError(err.message || 'Unable to load delivery information')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadData()
  }, [loadData])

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
            (item) => item.resource_type === line.resource_type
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

  const selectedGroup = groups.find(
    (group) => group.key === selectedKey
  )

  const isAlreadyAssigned = (group) =>
    deliveries.some(
      (delivery) =>
        delivery.allocation_id === group.allocation_id &&
        delivery.request_id === group.request_id &&
        delivery.depot_id === group.depot_id
    )

  async function createDelivery(event) {
    event.preventDefault()

    if (!selectedGroup) {
      setError('Please select an allocation first.')
      return
    }

    if (isAlreadyAssigned(selectedGroup)) {
      setError('A delivery has already been assigned for this request and depot.')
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
      setNotes('')
      await loadData()
    } catch (err) {
      setError(err.message || 'Unable to assign delivery')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Delivery Management
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Assign committed relief allocations to volunteers.
          </p>
        </div>

        <button
          onClick={loadData}
          disabled={loading}
          className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium hover:bg-slate-50 disabled:opacity-50"
        >
          {loading ? 'Refreshing...' : 'Refresh'}
        </button>
      </div>

      {error && (
        <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
          {error}
        </p>
      )}

      {success && (
        <p className="rounded-lg bg-green-50 p-3 text-sm text-green-700">
          {success}
        </p>
      )}

      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="text-lg font-semibold text-slate-900">
          Assign a volunteer
        </h2>

        <p className="mt-1 text-sm text-slate-500">
          Select an available committed allocation group and assign it to a volunteer.
        </p>

        {loading ? (
          <p className="mt-5 text-sm text-slate-500">
            Loading allocations...
          </p>
        ) : groups.length === 0 ? (
          <p className="mt-5 rounded-lg bg-amber-50 p-4 text-sm text-amber-800">
            No committed allocation lines with depot information were found.
            Commit an allocation first.
          </p>
        ) : (
          <form onSubmit={createDelivery} className="mt-5 space-y-4">
            <div>
              <label className="mb-1 block text-sm font-medium text-slate-700">
                Allocation, request and pickup depot
              </label>

              <select
                value={selectedKey}
                onChange={(event) => setSelectedKey(event.target.value)}
                required
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="">Select an allocation</option>

                {groups.map((group) => (
                  <option key={group.key} value={group.key}>
                    {group.allocation_id} | {group.request_id} | {DEPOTS[group.depot_id] || group.depot_id}
                    {isAlreadyAssigned(group) ? ' (Already assigned)' : ''}
                  </option>
                ))}
              </select>
            </div>

            {selectedGroup && (
              <div className="rounded-lg bg-slate-50 p-4">
                <p className="text-sm font-medium text-slate-700">
                  Resources to deliver
                </p>

                <div className="mt-2 flex flex-wrap gap-2">
                  {selectedGroup.items.map((item) => (
                    <span
                      key={item.resource_type}
                      className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"
                    >
                      {RESOURCE_NAMES[item.resource_type] || item.resource_type}
                      : <strong>{item.quantity}</strong>
                    </span>
                  ))}
                </div>
              </div>
            )}

            <div>
              <label className="mb-1 block text-sm font-medium text-slate-700">
                Assign volunteer
              </label>

              <select
                value={volunteerId}
                onChange={(event) => setVolunteerId(event.target.value)}
                required
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {VOLUNTEERS.map((volunteer) => (
                  <option key={volunteer.user_id} value={volunteer.user_id}>
                    {volunteer.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-sm font-medium text-slate-700">
                Notes (optional)
              </label>

              <textarea
                value={notes}
                onChange={(event) => setNotes(event.target.value)}
                rows="2"
                placeholder="Add instructions for the volunteer..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <button
              type="submit"
              disabled={
                saving ||
                !selectedGroup ||
                isAlreadyAssigned(selectedGroup)
              }
              className="rounded-lg bg-sky-700 px-5 py-2.5 text-sm font-medium text-white hover:bg-sky-800 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {saving ? 'Assigning...' : 'Assign delivery'}
            </button>
          </form>
        )}
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-lg font-semibold text-slate-900">
            Existing delivery assignments
          </h2>

          <span className="rounded-full bg-sky-100 px-3 py-1 text-xs font-medium text-sky-700">
            {deliveries.length} total
          </span>
        </div>

        {loading ? (
          <p className="mt-4 text-sm text-slate-500">Loading...</p>
        ) : deliveries.length === 0 ? (
          <p className="mt-4 text-sm text-slate-500">
            No deliveries have been assigned yet.
          </p>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-100">
                <tr>
                  <th className="px-3 py-3">Delivery</th>
                  <th className="px-3 py-3">Request</th>
                  <th className="px-3 py-3">Volunteer</th>
                  <th className="px-3 py-3">Depot</th>
                  <th className="px-3 py-3">Status</th>
                </tr>
              </thead>

              <tbody>
                {deliveries.map((delivery) => (
                  <tr
                    key={delivery.delivery_id}
                    className="border-t border-slate-100"
                  >
                    <td className="px-3 py-3 font-medium">
                      {delivery.delivery_id}
                    </td>
                    <td className="px-3 py-3">
                      {delivery.request_id}
                    </td>
                    <td className="px-3 py-3">
                      {VOLUNTEERS.find(
                        (v) => v.user_id === delivery.volunteer_id
                      )?.name || delivery.volunteer_id}
                    </td>
                    <td className="px-3 py-3">
                      {DEPOTS[delivery.depot_id] || delivery.depot_id}
                    </td>
                    <td className="px-3 py-3">
                      <span className="rounded-full bg-sky-100 px-2 py-1 text-xs font-medium text-sky-700">
                        {delivery.status.replaceAll('_', ' ')}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
