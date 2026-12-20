import { useRef, useState } from 'react'
import {
  CheckCircle2,
  Layers,
  MapPin,
  Send,
  Shirt,
  Sparkles,
  Upload,
  Utensils,
} from 'lucide-react'
import { api } from '../services'
import { uploadImage, checkImage } from '../services/upload'
import { LocationPicker } from '../maps'
import { RESOURCE_TYPE, SEVERITY, VULNERABLE_GROUP } from '../constants/enums'
import { Button, Card, ErrorAlert } from '../components'

const DEPOTS = [
  ['DEP-0001', 'Connaught Place'],
  ['DEP-0002', 'Rohini'],
  ['DEP-0003', 'Dwarka'],
]

const TYPES = [
  {
    type: RESOURCE_TYPE.BLANKETS,
    label: 'Blankets',
    hint: 'Heavy woollen & thermal blankets',
    icon: Layers,
    iconTone: 'bg-slate-100 text-wl-navy',
  },
  {
    type: RESOURCE_TYPE.WINTER_CLOTHES,
    label: 'Winter Clothes',
    hint: 'Sweaters, jackets & warm layers',
    icon: Shirt,
    iconTone: 'bg-wl-orange-soft text-wl-orange',
  },
  {
    type: RESOURCE_TYPE.FOOD,
    label: 'Food',
    hint: 'Essential rations & warm meal kits',
    icon: Utensils,
    iconTone: 'bg-wl-success-bg text-wl-success',
  },
]

const GROUP_LABELS = {
  [VULNERABLE_GROUP.CHILDREN]: 'Children',
  [VULNERABLE_GROUP.ELDERLY]: 'Elderly',
  [VULNERABLE_GROUP.PREGNANT]: 'Pregnant',
  [VULNERABLE_GROUP.DISABLED]: 'Disabled',
  [VULNERABLE_GROUP.HOMELESS]: 'Homeless',
}

const field =
  'mt-1.5 w-full rounded-xl border border-wl-border-strong bg-white px-3.5 py-2.5 text-sm text-wl-text transition-colors focus:border-wl-navy focus:outline-none'

const emptyQuantities = {
  [RESOURCE_TYPE.BLANKETS]: '0',
  [RESOURCE_TYPE.WINTER_CLOTHES]: '0',
  [RESOURCE_TYPE.FOOD]: '0',
}

export default function CreateForm({ role, onDone }) {
  const isRequest = role === 'REQUESTER'

  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [busy, setBusy] = useState(false)
  const [aiBusy, setAiBusy] = useState(false)

  const [depotId, setDepotId] = useState(DEPOTS[0][0])
  const [beneficiaries, setBeneficiaries] = useState('')
  const [severity, setSeverity] = useState(SEVERITY.MEDIUM)
  const [quantities, setQuantities] = useState(emptyQuantities)

  const [aiExtraction, setAiExtraction] = useState(null)
  const [aiSource, setAiSource] = useState('')
  const [evidence, setEvidence] = useState([])
  const [vulnerableGroups, setVulnerableGroups] = useState([])
  // Where help is needed: {lat, lng} picked on the map, null until chosen
  const [location, setLocation] = useState(null)
  // File -> s3 key, so a photo is uploaded once and reused for both AI extraction and submit
  const uploadedKeys = useRef(new Map())

  async function ensureEvidenceKeys() {
    const keys = []
    for (const file of evidence) {
      if (!uploadedKeys.current.has(file)) {
        uploadedKeys.current.set(file, await uploadImage(file, 'REQUEST_EVIDENCE'))
      }
      keys.push(uploadedKeys.current.get(file))
    }
    return keys
  }

  function toggleGroup(group) {
    setVulnerableGroups((previous) =>
      previous.includes(group)
        ? previous.filter((g) => g !== group)
        : [...previous, group],
    )
  }

  function updateQuantity(type, rawValue) {
    if (rawValue === '') {
      setQuantities((previous) => ({ ...previous, [type]: '' }))
      return
    }
    const parsed = Math.max(0, Math.floor(Number(rawValue) || 0))
    setQuantities((previous) => ({
      ...previous,
      [type]: String(parsed),
    }))
  }

  async function generateWithAI() {
    const form = document.querySelector('#create-relief-form')
    const description = form?.elements.description?.value?.trim()

    if (!description || description.length < 10) {
      setError(
        'Enter at least 10 characters in the description before using AI.',
      )
      return
    }

    setError('')
    setSuccess('')
    setAiBusy(true)

    try {
      // Photos are uploaded first so the AI can read them as well as the text
      const image_keys = await ensureEvidenceKeys()

      const result = await api.ai.extract({
        description,
        language: 'en',
        image_keys,
      })

      const extraction = result?.extraction

      if (!extraction) {
        throw new Error('The AI response did not contain an extraction.')
      }

      setAiExtraction(extraction)
      setAiSource(result.source || 'UNKNOWN')

      if (extraction.beneficiaries != null) {
        setBeneficiaries(String(extraction.beneficiaries))
      }

      if (extraction.severity) {
        setSeverity(extraction.severity)
      }

      const extractedQuantities = { ...emptyQuantities }

      ;(extraction.items || []).forEach((item) => {
        if (
          Object.prototype.hasOwnProperty.call(
            extractedQuantities,
            item.resource_type,
          )
        ) {
          extractedQuantities[item.resource_type] = String(item.quantity || 0)
        }
      })

      setQuantities(extractedQuantities)

      // Pre-fill suggested groups, keeping anything the person already chose
      const suggested = (extraction.vulnerable_groups || []).filter(
        (g) => g in GROUP_LABELS,
      )
      setVulnerableGroups((previous) => [...new Set([...previous, ...suggested])])
    } catch (err) {
      setError(
        err.message ||
          'AI extraction failed. Please enter the details manually.',
      )
    } finally {
      setAiBusy(false)
    }
  }

  async function submit(e) {
    e.preventDefault()

    const form = e.currentTarget
    const values = Object.fromEntries(new FormData(form))

    const items = TYPES.filter(
      ({ type }) => Number(quantities[type]) > 0,
    ).map(({ type }) => ({
      resource_type: type,
      [isRequest ? 'quantity_requested' : 'quantity']: Number(
        quantities[type],
      ),
    }))

    if (!items.length) {
      setError('Enter a quantity of 1 or more for at least one essential.')
      return
    }

    if (isRequest && !location) {
      setError('Mark the location on the map, or use "Use my location".')
      return
    }

    setError('')
    setSuccess('')
    setBusy(true)

    try {
      if (isRequest) {
        // Store the reviewed form values alongside the original AI response.
        const reviewedExtraction = aiExtraction
          ? {
              ...aiExtraction,
              beneficiaries: Number(beneficiaries),
              severity,
              vulnerable_groups: vulnerableGroups,
              items: items.map((item) => ({
                resource_type: item.resource_type,
                quantity: item.quantity_requested,
              })),
            }
          : null

        const image_keys = await ensureEvidenceKeys()

        await api.requests.create({
          description: values.description,
          language: 'en',
          beneficiaries: Number(beneficiaries),
          severity,
          location: {
            lat: location.lat,
            lng: location.lng,
            address: values.address,
            area_label: values.address,
          },
          vulnerable_groups: vulnerableGroups,
          image_keys,
          ai_extraction: reviewedExtraction,
          items,
        })

        setSuccess('Relief request submitted successfully.')
        setBeneficiaries('')
        setSeverity(SEVERITY.MEDIUM)
        setQuantities(emptyQuantities)
        setAiExtraction(null)
        setAiSource('')
        setEvidence([])
        setVulnerableGroups([])
        setLocation(null)
        uploadedKeys.current = new Map()
      } else {
        await api.donations.create({
          depot_id: depotId,
          items,
          note: values.note || '',
        })

        setSuccess('Thank you! Your donation was received and added to stock.')
        setQuantities(emptyQuantities)
      }

      form.reset()
      onDone?.()
    } catch (err) {
      setError(err.message || 'Submission failed. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  const selectedItems = TYPES.filter(
    ({ type }) => Number(quantities[type]) > 0,
  ).map(({ type, label }) => ({
    type,
    label,
    qty: Number(quantities[type]),
  }))
  const totalUnits = selectedItems.reduce((sum, item) => sum + item.qty, 0)
  const selectedDepotName =
    DEPOTS.find(([id]) => id === depotId)?.[1] || depotId

  return (
    <Card
      title={isRequest ? 'Relief Request Details' : 'Donation Details'}
      subtitle={
        isRequest
          ? 'Tell us what resources are needed and where they should be delivered.'
          : 'Choose a receiving depot and enter the quantities you would like to contribute.'
      }
    >
      <form
        id="create-relief-form"
        onSubmit={submit}
        className="space-y-6 text-sm"
      >
        {isRequest ? (
          <div className="space-y-4">
            <label className="block font-medium text-wl-navy">
              What is needed?
              <input
                name="description"
                required
                minLength={10}
                maxLength={2000}
                className={field}
                placeholder="e.g. 12 people including children in Old Delhi need warm blankets and food..."
              />
            </label>

            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-wl-border bg-wl-bg-subtle/70 p-3.5">
              <p className="text-xs text-wl-text-muted">
                Let AI pre-fill people count, urgency, and quantities from your
                description.
              </p>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                icon={Sparkles}
                loading={aiBusy}
                disabled={busy}
                onClick={generateWithAI}
              >
                {aiBusy ? 'Analysing...' : 'Generate with AI'}
              </Button>
            </div>

            {aiExtraction && (
              <div className="rounded-xl border border-sky-200 bg-sky-50/70 p-4">
                <h3 className="font-semibold text-wl-navy">
                  AI extraction completed
                </h3>
                <p className="mt-1 text-xs text-wl-text-muted">
                  Source: {aiSource} · Confidence:{' '}
                  {Math.round((Number(aiExtraction.confidence) || 0) * 100)}%
                </p>
                {aiExtraction.summary && (
                  <p className="mt-2 text-sm text-wl-text">
                    {aiExtraction.summary}
                  </p>
                )}
                <p className="mt-2 text-xs font-medium text-amber-800">
                  Please review and edit all suggested values before submitting.
                  {aiExtraction.requires_human_verification
                    ? ' Human verification is required.'
                    : ''}
                </p>
              </div>
            )}

            <div className="grid gap-4 sm:grid-cols-3">
              <label className="block font-medium text-wl-navy">
                Area / Location
                <input
                  name="address"
                  required
                  minLength={3}
                  placeholder="e.g. Old Delhi"
                  className={field}
                />
              </label>

              <label className="block font-medium text-wl-navy">
                People
                <input
                  name="beneficiaries"
                  type="number"
                  min="1"
                  required
                  value={beneficiaries}
                  onChange={(e) => setBeneficiaries(e.target.value)}
                  placeholder="e.g. 12"
                  className={field}
                />
              </label>

              <label className="block font-medium text-wl-navy">
                Severity
                <select
                  name="severity"
                  value={severity}
                  onChange={(e) => setSeverity(e.target.value)}
                  className={field}
                >
                  {[
                    SEVERITY.LOW,
                    SEVERITY.MEDIUM,
                    SEVERITY.HIGH,
                    SEVERITY.CRITICAL,
                  ].map((value) => (
                    <option key={value} value={value}>
                      {value}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <div>
              <p className="mb-2 font-medium text-wl-navy">Pin the location</p>
              <LocationPicker
                value={location}
                onChange={(coords) => {
                  setLocation(coords)
                  setError('')
                }}
                height="280px"
                disabled={busy}
              />
            </div>

            <fieldset>
              <legend className="font-medium text-wl-navy">
                Vulnerable groups{' '}
                <span className="font-normal text-wl-text-subtle">
                  (optional)
                </span>
              </legend>
              <div className="mt-2 flex flex-wrap gap-2">
                {Object.entries(GROUP_LABELS).map(([group, label]) => {
                  const selected = vulnerableGroups.includes(group)
                  return (
                    <button
                      key={group}
                      type="button"
                      onClick={() => toggleGroup(group)}
                      aria-pressed={selected}
                      className={[
                        'rounded-full border px-3.5 py-1.5 text-xs font-medium transition-colors',
                        selected
                          ? 'border-wl-orange bg-wl-orange-soft/60 text-wl-navy'
                          : 'border-wl-border bg-white text-wl-text-muted hover:border-wl-border-strong hover:bg-wl-bg-subtle/50',
                      ].join(' ')}
                    >
                      {label}
                    </button>
                  )
                })}
              </div>
            </fieldset>
          </div>
        ) : (
          <div>
            <p className="mb-2.5 font-medium text-wl-navy">
              1. Select Receiving Depot
            </p>
            <div className="grid gap-3 sm:grid-cols-3">
              {DEPOTS.map(([id, name]) => {
                const selected = depotId === id
                return (
                  <button
                    key={id}
                    type="button"
                    onClick={() => setDepotId(id)}
                    aria-pressed={selected}
                    className={[
                      'flex items-start gap-2.5 rounded-xl border p-3.5 text-left transition-all',
                      selected
                        ? 'border-wl-orange bg-wl-orange-soft/60 shadow-2xs'
                        : 'border-wl-border bg-white hover:border-wl-border-strong hover:bg-wl-bg-subtle/50',
                    ].join(' ')}
                  >
                    <MapPin
                      className={`mt-0.5 h-4 w-4 shrink-0 ${
                        selected ? 'text-wl-orange' : 'text-wl-text-subtle'
                      }`}
                      aria-hidden="true"
                    />
                    <div className="min-w-0">
                      <p className="font-semibold text-wl-navy">{name}</p>
                      <p className="text-xs text-wl-text-subtle">{id}</p>
                    </div>
                  </button>
                )
              })}
            </div>
          </div>
        )}

        {/* Essential Categories */}
        <div>
          <p className="mb-2.5 font-medium text-wl-navy">
            {isRequest
              ? 'Requested Essentials (Quantities)'
              : '2. Essential Categories & Quantities'}
          </p>
          <div className="grid gap-3 sm:grid-cols-3">
            {TYPES.map(({ type, label, hint, icon: Icon, iconTone }) => (
              <div
                key={type}
                className="flex flex-col justify-between rounded-xl border border-wl-border bg-wl-bg-subtle/40 p-4 transition-colors focus-within:border-wl-navy focus-within:bg-white"
              >
                <div className="flex items-start gap-3">
                  <div
                    className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${iconTone}`}
                  >
                    <Icon className="h-4 w-4" aria-hidden="true" />
                  </div>
                  <div className="min-w-0">
                    <label
                      htmlFor={`qty-${type}`}
                      className="block font-semibold text-wl-navy"
                    >
                      {label}
                    </label>
                    <p className="mt-0.5 text-xs text-wl-text-subtle">{hint}</p>
                  </div>
                </div>

                <input
                  id={`qty-${type}`}
                  name={type}
                  type="number"
                  min="0"
                  step="1"
                  value={quantities[type]}
                  onChange={(e) => updateQuantity(type, e.target.value)}
                  className="mt-3 w-full rounded-lg border border-wl-border-strong bg-white px-3 py-2 text-sm font-semibold text-wl-navy tabular-nums focus:border-wl-navy focus:outline-none"
                />
              </div>
            ))}
          </div>
        </div>

        {!isRequest && (
          <label className="block font-medium text-wl-navy">
            3. Donation Note{' '}
            <span className="font-normal text-wl-text-subtle">(optional)</span>
            <textarea
              name="note"
              rows={3}
              maxLength={300}
              placeholder="e.g. Clean woollen blankets and children's sweaters packed in two cartons."
              className={field}
            />
          </label>
        )}

        {isRequest && (
          <div className="rounded-xl border border-dashed border-wl-border-strong bg-wl-bg-subtle/40 p-4">
            <label className="block font-medium text-wl-navy">
              <span className="inline-flex items-center gap-2">
                <Upload className="h-4 w-4 text-wl-orange" aria-hidden="true" />
                Photos as evidence (optional, up to 3)
              </span>
              <input
                type="file"
                multiple
                accept="image/jpeg,image/png,image/webp"
                onChange={(e) => {
                  const files = [...e.target.files]
                  const problem =
                    files.length > 3
                      ? 'Choose at most 3 photos.'
                      : files.map(checkImage).find(Boolean)
                  if (problem) {
                    setError(problem)
                    e.target.value = ''
                    setEvidence([])
                    return
                  }
                  setError('')
                  setEvidence(files)
                }}
                className="mt-2 block w-full text-xs font-normal text-wl-text-muted file:mr-3 file:rounded-lg file:border-0 file:bg-wl-navy file:px-3 file:py-2 file:text-xs file:font-medium file:text-white hover:file:bg-wl-navy-secondary"
              />
            </label>
          </div>
        )}

        {/* Live Summary */}
        {selectedItems.length > 0 && (
          <div className="rounded-xl border border-wl-border bg-wl-bg-subtle/70 px-4 py-3 text-xs text-wl-text-muted sm:text-sm">
            <span className="font-semibold text-wl-navy">Summary: </span>
            {selectedItems.map((i) => `${i.qty} ${i.label}`).join(', ')} (
            <strong>{totalUnits}</strong> total units)
            {!isRequest && (
              <>
                {' '}
                → <strong>{selectedDepotName}</strong> ({depotId})
              </>
            )}
          </div>
        )}

        <ErrorAlert message={error} onDismiss={() => setError('')} />

        {success && (
          <div
            role="status"
            className="flex items-center gap-2.5 rounded-xl border border-wl-success-border bg-wl-success-bg px-4 py-3 text-sm font-medium text-wl-success"
          >
            <CheckCircle2 className="h-5 w-5 shrink-0" aria-hidden="true" />
            <span>{success}</span>
          </div>
        )}

        <Button
          type="submit"
          variant="accent"
          size="lg"
          fullWidth
          loading={busy}
          disabled={aiBusy}
          icon={Send}
        >
          {busy
            ? 'Submitting...'
            : isRequest
              ? 'Submit Request'
              : 'Submit Donation'}
        </Button>
      </form>
    </Card>
  )
}
