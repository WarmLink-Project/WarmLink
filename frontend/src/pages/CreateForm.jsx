import { useState } from 'react'
import { api } from '../services'

const DEPOTS = [['DEP-0001', 'Connaught Place'], ['DEP-0002', 'Rohini'], ['DEP-0003', 'Dwarka']]
const TYPES = [['BLANKETS', 'Blankets'], ['WINTER_CLOTHES', 'Winter clothes'], ['FOOD', 'Food']]
const field = 'mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm'

export default function CreateForm({ role, onDone }) {
  const isRequest = role === 'REQUESTER'
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    const form = e.currentTarget
    const v = Object.fromEntries(new FormData(form))
    const items = TYPES.filter(([t]) => Number(v[t]) > 0)
      .map(([t]) => ({ resource_type: t, [isRequest ? 'quantity_requested' : 'quantity']: Number(v[t]) }))
    if (!items.length) return setError('Enter a quantity for at least one item.')
    setError('')
    setBusy(true)
    try {
      if (isRequest) {
        // Fixed Delhi point until the map picker is added
        await api.requests.create({ description: v.description, language: 'en', beneficiaries: Number(v.beneficiaries), severity: v.severity,
          location: { lat: 28.6139, lng: 77.209, address: v.address, area_label: v.address }, vulnerable_groups: [], image_keys: [], ai_extraction: null, items })
      } else {
        await api.donations.create({ depot_id: v.depot_id, items, note: '' })
      }
      form.reset()
      onDone()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="mb-6 grid gap-3 rounded-xl border border-slate-200 bg-white p-4 text-sm font-medium sm:grid-cols-3">
      {isRequest ? (
        <>
          <label className="sm:col-span-3">What is needed?<input name="description" required minLength={10} maxLength={1000} className={field} /></label>
          <label>Area<input name="address" required minLength={3} className={field} /></label>
          <label>People<input name="beneficiaries" type="number" min="1" required className={field} /></label>
          <label>Severity<select name="severity" defaultValue="MEDIUM" className={field}>{['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'].map((s) => <option key={s}>{s}</option>)}</select></label>
        </>
      ) : (
        <label className="sm:col-span-3">Depot<select name="depot_id" className={field}>{DEPOTS.map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select></label>
      )}
      {TYPES.map(([t, label]) => <label key={t}>{label}<input name={t} type="number" min="0" className={field} /></label>)}
      {error && <p role="alert" className="text-red-700 sm:col-span-3">{error}</p>}
      <button disabled={busy} className="rounded-lg bg-sky-600 py-2 text-white disabled:opacity-60 sm:col-span-3">{isRequest ? 'Submit request' : 'Add donation'}</button>
    </form>
  )
}
