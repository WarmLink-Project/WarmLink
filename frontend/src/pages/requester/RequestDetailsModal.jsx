import { MapPin } from 'lucide-react'
import { RESOURCE_TYPE } from '../../constants/enums'
import {
  Button,
  ErrorAlert,
  LoadingState,
  Modal,
  SeverityBadge,
  StatusBadge,
} from '../../components'

const RESOURCE_LABELS = {
  [RESOURCE_TYPE.BLANKETS]: 'Blankets',
  [RESOURCE_TYPE.WINTER_CLOTHES]: 'Winter Clothes',
  [RESOURCE_TYPE.FOOD]: 'Food',
}

function formatDate(iso) {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

export default function RequestDetailsModal({
  request,
  loading,
  error,
  onClose,
}) {
  return (
    <Modal
      open={Boolean(request)}
      onClose={onClose}
      size="lg"
      title={request ? `Request ${request.request_id}` : 'Request Details'}
      description={
        request ? `Submitted on ${formatDate(request.created_at)}` : ''
      }
      footer={
        <Button variant="outline" onClick={onClose}>
          Close
        </Button>
      }
    >
      {loading ? (
        <LoadingState label="Loading request details..." />
      ) : (
        <div className="space-y-4 text-sm">
          <ErrorAlert message={error} />

          {request && (
            <>
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge status={request.status} />
                <SeverityBadge severity={request.severity} />
                <span className="text-xs text-wl-text-subtle">
                  {request.beneficiaries} beneficiaries
                </span>
              </div>

              <div className="rounded-xl border border-wl-border bg-wl-bg-subtle/60 p-4">
                <p className="text-xs font-semibold text-wl-text-subtle uppercase">
                  Description
                </p>
                <p className="mt-1 text-wl-text">{request.description}</p>
                {request.location?.address && (
                  <p className="mt-2 inline-flex items-center gap-1.5 text-xs text-wl-text-muted">
                    <MapPin
                      className="h-3.5 w-3.5 text-wl-orange"
                      aria-hidden="true"
                    />
                    {request.location.address}
                  </p>
                )}
              </div>

              {request.vulnerable_groups?.length > 0 && (
                <div>
                  <p className="mb-1.5 text-xs font-semibold text-wl-text-subtle uppercase">
                    Vulnerable Groups
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {request.vulnerable_groups.map((group) => (
                      <span
                        key={group}
                        className="rounded-full border border-wl-border bg-white px-2.5 py-0.5 text-xs font-medium text-wl-navy"
                      >
                        {group.replaceAll('_', ' ')}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              <div>
                <p className="mb-2 text-xs font-semibold text-wl-text-subtle uppercase">
                  Itemised Fulfilment
                </p>
                <div className="divide-y divide-wl-border rounded-xl border border-wl-border">
                  {(request.items || []).map((item) => (
                    <div
                      key={item.resource_type}
                      className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5"
                    >
                      <span className="font-medium text-wl-navy">
                        {RESOURCE_LABELS[item.resource_type] ||
                          item.resource_type}
                      </span>
                      <span className="text-xs text-wl-text-muted">
                        Requested: <strong>{item.quantity_requested}</strong> ·
                        Allocated:{' '}
                        <strong>{item.quantity_allocated ?? 0}</strong> ·
                        Delivered:{' '}
                        <strong>{item.quantity_delivered ?? 0}</strong>
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              {request.verification && (
                <div className="rounded-xl border border-wl-border bg-white p-4">
                  <p className="text-xs font-semibold text-wl-text-subtle uppercase">
                    Verification Note
                  </p>
                  <p className="mt-1 text-wl-text">
                    Decision: <strong>{request.verification.decision}</strong>
                    {request.verification.reason
                      ? ` — ${request.verification.reason}`
                      : ''}
                  </p>
                </div>
              )}

              {request.image_urls?.length > 0 && (
                <div>
                  <p className="mb-2 text-xs font-semibold text-wl-text-subtle uppercase">
                    Uploaded Evidence
                  </p>
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                    {request.image_urls.map((url, idx) => (
                      <img
                        key={idx}
                        src={url}
                        alt={`Request evidence ${idx + 1}`}
                        className="h-28 w-full rounded-xl border border-wl-border object-cover"
                      />
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </Modal>
  )
}
