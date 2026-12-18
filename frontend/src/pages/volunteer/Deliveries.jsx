
import { useCallback, useEffect, useState } from 'react'
import { api } from '../../services'
import { useAuth } from '../../context/AuthContext'
import { DELIVERY_STATUS } from '../../constants/enums'
import { uploadImage, checkImage } from '../../services/upload'

const STEPS = [
  DELIVERY_STATUS.ASSIGNED,
  DELIVERY_STATUS.ACCEPTED,
  DELIVERY_STATUS.PICKED_UP,
  DELIVERY_STATUS.IN_TRANSIT,
  DELIVERY_STATUS.DELIVERED,
]

const NEXT_LABEL = {
  ASSIGNED: 'Accept delivery',
  ACCEPTED: 'Confirm pickup',
  PICKED_UP: 'Start transit',
  IN_TRANSIT: 'Mark delivered',
}

const RESOURCE_LABEL = {
  BLANKETS: 'Blankets',
  WINTER_CLOTHES: 'Winter Clothes',
  FOOD: 'Food',
}

export default function Deliveries() {
  const { user } = useAuth()
  const [deliveries, setDeliveries] = useState([])
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState(null)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [proofs, setProofs] = useState({})

  const loadDeliveries = useCallback(async () => {
    setLoading(true)
    setError('')

    try {
      const result = await api.deliveries.list()
      setDeliveries(result.items || [])
    } catch (err) {
      setError(err.message || 'Could not load deliveries')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadDeliveries()
  }, [loadDeliveries])

  async function advanceDelivery(delivery) {
    const currentIndex = STEPS.indexOf(delivery.status)
    const nextStatus = STEPS[currentIndex + 1]

    if (!nextStatus) return

    const proofFile = proofs[delivery.delivery_id]
    if (nextStatus === DELIVERY_STATUS.DELIVERED && !proofFile) {
      setError('Add a proof photo before marking this delivery as delivered.')
      return
    }

    setBusyId(delivery.delivery_id)
    setError('')
    setMessage('')

    try {
      const update = { status: nextStatus }
      if (nextStatus === DELIVERY_STATUS.DELIVERED) {
        update.proof_key = await uploadImage(proofFile, 'DELIVERY_PROOF')
      }
      await api.deliveries.updateStatus(delivery.delivery_id, update)

      setMessage(`${delivery.delivery_id} updated to ${nextStatus.replaceAll('_', ' ')}`)
      await loadDeliveries()
    } catch (err) {
      setError(err.message || 'Could not update delivery')
    } finally {
      setBusyId(null)
    }
  }

  const activeCount = deliveries.filter((d) => d.status !== 'DELIVERED').length
  const completedCount = deliveries.filter((d) => d.status === 'DELIVERED').length

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">My Deliveries</h1>
          <p className="mt-1 text-sm text-slate-500">
            Manage your assigned winter-relief deliveries.
          </p>
        </div>

        <button
          onClick={loadDeliveries}
          disabled={loading}
          className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium hover:bg-slate-50 disabled:opacity-50"
        >
          {loading ? 'Refreshing...' : 'Refresh'}
        </button>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <Summary label="Total assigned" value={deliveries.length} />
        <Summary label="Active deliveries" value={activeCount} />
        <Summary label="Completed" value={completedCount} />
      </div>

      {error && (
        <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>
      )}

      {message && (
        <p className="rounded-lg bg-green-50 p-3 text-sm text-green-700">{message}</p>
      )}

      {loading ? (
        <p className="py-10 text-center text-slate-500">Loading deliveries...</p>
      ) : deliveries.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <h2 className="font-semibold text-slate-800">No deliveries assigned yet</h2>
          <p className="mt-2 text-sm text-slate-500">
            Your NGO coordinator will assign deliveries after an allocation is committed.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {deliveries.map((delivery) => {
            const currentIndex = STEPS.indexOf(delivery.status)
            const completed = delivery.status === 'DELIVERED'

            return (
              <article
                key={delivery.delivery_id}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h2 className="font-semibold text-slate-900">
                      Delivery {delivery.delivery_id}
                    </h2>
                    <p className="mt-1 text-sm text-slate-500">
                      Request: {delivery.request_id}
                    </p>
                  </div>

                  <span className={`rounded-full px-3 py-1 text-xs font-semibold ${
                    completed
                      ? 'bg-green-100 text-green-700'
                      : 'bg-sky-100 text-sky-700'
                  }`}>
                    {delivery.status.replaceAll('_', ' ')}
                  </span>
                </div>

                <div className="mt-5 grid gap-4 sm:grid-cols-2">
                  <div className="rounded-lg bg-slate-50 p-3">
                    <p className="text-xs font-medium uppercase text-slate-500">Pickup</p>
                    <p className="mt-1 text-sm font-medium text-slate-800">
                      {delivery.pickup_location?.address || delivery.depot_id}
                    </p>
                  </div>

                  <div className="rounded-lg bg-slate-50 p-3">
                    <p className="text-xs font-medium uppercase text-slate-500">Drop location</p>
                    <p className="mt-1 text-sm font-medium text-slate-800">
                      {delivery.drop_location?.address || 'Address unavailable'}
                    </p>
                  </div>
                </div>

                <div className="mt-4">
                  <p className="mb-2 text-xs font-medium uppercase text-slate-500">Items to deliver</p>
                  <div className="flex flex-wrap gap-2">
                    {(delivery.items || []).map((item) => (
                      <span
                        key={item.resource_type}
                        className="rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-700"
                      >
                        {RESOURCE_LABEL[item.resource_type] || item.resource_type}: <strong>{item.quantity}</strong>
                      </span>
                    ))}
                  </div>
                </div>

                <div className="mt-5">
                  <div className="mb-2 flex justify-between text-xs text-slate-500">
                    <span>Delivery progress</span>
                    <span>{currentIndex + 1} / {STEPS.length}</span>
                  </div>

                  <div className="flex gap-1">
                    {STEPS.map((step, index) => (
                      <div
                        key={step}
                        title={step.replaceAll('_', ' ')}
                        className={`h-2 flex-1 rounded-full ${
                          index <= currentIndex ? 'bg-sky-600' : 'bg-slate-200'
                        }`}
                      />
                    ))}
                  </div>

                  <div className="mt-2 flex flex-wrap justify-between gap-1 text-xs text-slate-400">
                    <span>Assigned</span>
                    <span>Accepted</span>
                    <span>Picked up</span>
                    <span>In transit</span>
                    <span>Delivered</span>
                  </div>
                </div>

                {delivery.status === 'IN_TRANSIT' && (
                  <label className="mt-5 block text-sm font-medium text-slate-700">
                    Proof photo (required to finish)
                    <input
                      type="file"
                      accept="image/jpeg,image/png,image/webp"
                      onChange={(e) => {
                        const file = e.target.files[0]
                        const problem = file ? checkImage(file) : ''
                        if (problem) { setError(problem); e.target.value = ''; return }
                        setError('')
                        setProofs((p) => ({ ...p, [delivery.delivery_id]: file }))
                      }}
                      className="mt-1 block w-full text-sm file:mr-3 file:rounded-lg file:border-0 file:bg-slate-100 file:px-3 file:py-2"
                    />
                  </label>
                )}

                {!completed && (
                  <button
                    onClick={() => advanceDelivery(delivery)}
                    disabled={busyId === delivery.delivery_id}
                    className="mt-5 w-full rounded-lg bg-sky-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-sky-800 disabled:opacity-50 sm:w-auto"
                  >
                    {busyId === delivery.delivery_id
                      ? 'Updating...'
                      : NEXT_LABEL[delivery.status] || 'Update status'}
                  </button>
                )}
              </article>
            )
          })}
        </div>
      )}

      <p className="text-xs text-slate-400">
        Signed in as {user.name}
      </p>
    </div>
  )
}

function Summary({ label, value }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4">
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-2 text-2xl font-bold text-slate-900">{value}</p>
    </div>
  )
}
