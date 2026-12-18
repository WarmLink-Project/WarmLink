
import { useState } from 'react'
import { api } from '../services'
import { uploadImage, checkImage } from '../services/upload'

const DEPOTS = [
  ['DEP-0001', 'Connaught Place'],
  ['DEP-0002', 'Rohini'],
  ['DEP-0003', 'Dwarka'],
]

const TYPES = [
  ['BLANKETS', 'Blankets'],
  ['WINTER_CLOTHES', 'Winter clothes'],
  ['FOOD', 'Food'],
]

const field =
  'mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm'

const emptyQuantities = {
  BLANKETS: '0',
  WINTER_CLOTHES: '0',
  FOOD: '0',
}

export default function CreateForm({ role, onDone }) {
  const isRequest = role === 'REQUESTER'

  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [busy, setBusy] = useState(false)
  const [aiBusy, setAiBusy] = useState(false)

  const [beneficiaries, setBeneficiaries] = useState('')
  const [severity, setSeverity] = useState('MEDIUM')
  const [quantities, setQuantities] = useState(emptyQuantities)

  const [aiExtraction, setAiExtraction] = useState(null)
  const [aiSource, setAiSource] = useState('')
  const [evidence, setEvidence] = useState([])

  function updateQuantity(type, value) {
    setQuantities((previous) => ({
      ...previous,
      [type]: value,
    }))
  }

  async function generateWithAI() {
    const form = document.querySelector('#create-relief-form')
    const description = form?.elements.description?.value?.trim()

    if (!description || description.length < 10) {
      setError('Enter at least 10 characters in the description before using AI.')
      return
    }

    setError('')
    setSuccess('')
    setAiBusy(true)

    try {
      const result = await api.ai.extract({
        description,
        language: 'en',
        image_keys: [],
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
        if (Object.prototype.hasOwnProperty.call(
          extractedQuantities,
          item.resource_type
        )) {
          extractedQuantities[item.resource_type] = String(item.quantity || 0)
        }
      })

      setQuantities(extractedQuantities)
    } catch (err) {
      setError(err.message || 'AI extraction failed. Please enter the details manually.')
    } finally {
      setAiBusy(false)
    }
  }

  async function submit(e) {
    e.preventDefault()

    const form = e.currentTarget
    const values = Object.fromEntries(new FormData(form))

    const items = TYPES
      .filter(([type]) => Number(quantities[type]) > 0)
      .map(([type]) => ({
        resource_type: type,
        [isRequest ? 'quantity_requested' : 'quantity']:
          Number(quantities[type]),
      }))

    if (!items.length) {
      setError('Enter a quantity for at least one item.')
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
              items: items.map((item) => ({
                resource_type: item.resource_type,
                quantity: item.quantity_requested,
              })),
            }
          : null

        const image_keys = await Promise.all(evidence.map((f) => uploadImage(f, 'REQUEST_EVIDENCE')))

        await api.requests.create({
          description: values.description,
          language: 'en',
          beneficiaries: Number(beneficiaries),
          severity,
          location: {
            lat: 28.6139,
            lng: 77.209,
            address: values.address,
            area_label: values.address,
          },
          vulnerable_groups: aiExtraction?.vulnerable_groups || [],
          image_keys,
          ai_extraction: reviewedExtraction,
          items,
        })

        setSuccess('Relief request submitted successfully.')
        setBeneficiaries('')
        setSeverity('MEDIUM')
        setQuantities(emptyQuantities)
        setAiExtraction(null)
        setAiSource('')
        setEvidence([])
      } else {
        await api.donations.create({
          depot_id: values.depot_id,
          items,
          note: values.note || '',
        })

        setSuccess('Thank you! Your donation was submitted successfully.')
        setQuantities(emptyQuantities)
      }

      form.reset()
      onDone()
    } catch (err) {
      setError(err.message || 'Submission failed. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form
      id="create-relief-form"
      onSubmit={submit}
      className="mb-6 grid gap-4 rounded-xl border border-slate-200 bg-white p-5 text-sm font-medium sm:grid-cols-3"
    >
      <div className="sm:col-span-3">
        <h2 className="text-lg font-semibold text-slate-900">
          {isRequest ? 'Create relief request' : 'Make a donation'}
        </h2>
        <p className="mt-1 font-normal text-slate-500">
          {isRequest
            ? 'Tell us what resources are needed.'
            : 'Contribute resources to support relief efforts.'}
        </p>
      </div>

      {isRequest ? (
        <>
          <label className="sm:col-span-3">
            What is needed?
            <input
              name="description"
              required
              minLength={10}
              maxLength={2000}
              className={field}
              placeholder="Describe the relief needs..."
            />
          </label>

          <div className="sm:col-span-3">
            <button
              type="button"
              onClick={generateWithAI}
              disabled={aiBusy || busy}
              className="rounded-lg bg-violet-700 px-4 py-2.5 text-white hover:bg-violet-800 disabled:opacity-60"
            >
              {aiBusy ? 'Analysing description...' : 'Generate with AI'}
            </button>

            <p className="mt-1 text-xs font-normal text-slate-500">
              AI suggestions will fill the fields below. Review and edit them before submitting.
            </p>
          </div>

          {aiExtraction && (
            <div className="sm:col-span-3 rounded-lg border border-violet-200 bg-violet-50 p-4">
              <h3 className="font-semibold text-violet-900">
                AI extraction completed
              </h3>

              <p className="mt-1 text-xs font-normal text-violet-800">
                Source: {aiSource} · Confidence:{' '}
                {Math.round((Number(aiExtraction.confidence) || 0) * 100)}%
              </p>

              {aiExtraction.summary && (
                <p className="mt-2 font-normal text-slate-700">
                  {aiExtraction.summary}
                </p>
              )}

              <p className="mt-2 text-xs font-medium text-amber-800">
                Please verify and edit all suggested values before submitting.
                {aiExtraction.requires_human_verification
                  ? ' Human verification is required.'
                  : ''}
              </p>
            </div>
          )}

          <label>
            Area
            <input
              name="address"
              required
              minLength={3}
              className={field}
            />
          </label>

          <label>
            People
            <input
              name="beneficiaries"
              type="number"
              min="1"
              required
              value={beneficiaries}
              onChange={(e) => setBeneficiaries(e.target.value)}
              className={field}
            />
          </label>

          <label>
            Severity
            <select
              name="severity"
              value={severity}
              onChange={(e) => setSeverity(e.target.value)}
              className={field}
            >
              {['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'].map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>
          </label>
        </>
      ) : (
        <label className="sm:col-span-3">
          Select depot
          <select name="depot_id" required className={field}>
            {DEPOTS.map(([id, name]) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </select>
        </label>
      )}

      {TYPES.map(([type, label]) => (
        <label key={type}>
          {label}
          <input
            name={type}
            type="number"
            min="0"
            step="1"
            value={quantities[type]}
            onChange={(e) => updateQuantity(type, e.target.value)}
            className={field}
          />
        </label>
      ))}

      {!isRequest && (
        <label className="sm:col-span-3">
          Donation note (optional)
          <textarea
            name="note"
            rows="2"
            maxLength="500"
            placeholder="Add a message about your donation..."
            className={field}
          />
        </label>
      )}

      {isRequest && (
        <label className="sm:col-span-3">
          Photos as evidence (optional, up to 3)
          <input
            type="file"
            multiple
            accept="image/jpeg,image/png,image/webp"
            onChange={(e) => {
              const files = [...e.target.files]
              const problem = files.length > 3 ? 'Choose at most 3 photos.' : files.map(checkImage).find(Boolean)
              if (problem) { setError(problem); e.target.value = ''; setEvidence([]); return }
              setError('')
              setEvidence(files)
            }}
            className="mt-1 block w-full text-sm font-normal file:mr-3 file:rounded-lg file:border-0 file:bg-slate-100 file:px-3 file:py-2"
          />
        </label>
      )}

      {error && (
        <p role="alert" className="sm:col-span-3 text-red-700">
          {error}
        </p>
      )}

      {success && (
        <p className="sm:col-span-3 text-green-700">
          {success}
        </p>
      )}

      <button
        type="submit"
        disabled={busy || aiBusy}
        className="rounded-lg bg-sky-700 py-2.5 text-white hover:bg-sky-800 disabled:opacity-60 sm:col-span-3"
      >
        {busy
          ? 'Submitting...'
          : isRequest
            ? 'Submit request'
            : 'Submit donation'}
      </button>
    </form>
  )
}
