import { MapPin } from 'lucide-react'
import { RESOURCE_TYPE } from '../../constants/enums'
import { Button, Modal, StatusBadge } from '../../components'

const RESOURCE_LABELS = {
  [RESOURCE_TYPE.BLANKETS]: 'Blankets',
  [RESOURCE_TYPE.WINTER_CLOTHES]: 'Winter Clothes',
  [RESOURCE_TYPE.FOOD]: 'Food',
}

const DEPOT_NAMES = {
  'DEP-0001': 'Connaught Place',
  'DEP-0002': 'Rohini',
  'DEP-0003': 'Dwarka',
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

export default function DonationDetailsModal({ donation, onClose }) {
  const totalUnits = (donation?.items || []).reduce(
    (sum, item) => sum + Number(item.quantity || 0),
    0,
  )

  return (
    <Modal
      open={Boolean(donation)}
      onClose={onClose}
      size="md"
      title={donation ? `Donation ${donation.donation_id}` : 'Donation Details'}
      description={
        donation ? `Submitted on ${formatDate(donation.created_at)}` : ''
      }
      footer={
        <Button variant="outline" onClick={onClose}>
          Close
        </Button>
      }
    >
      {donation && (
        <div className="space-y-4 text-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <StatusBadge status={donation.status} />
            <span className="text-xs font-medium text-wl-text-muted">
              {totalUnits} total units contributed
            </span>
          </div>

          <div className="rounded-xl border border-wl-border bg-wl-bg-subtle/60 p-4">
            <p className="text-xs font-semibold text-wl-text-subtle uppercase">
              Receiving Depot
            </p>
            <p className="mt-1 inline-flex items-center gap-1.5 font-semibold text-wl-navy">
              <MapPin
                className="h-4 w-4 text-wl-orange"
                aria-hidden="true"
              />
              {DEPOT_NAMES[donation.depot_id] || donation.depot_id} (
              {donation.depot_id})
            </p>
          </div>

          <div>
            <p className="mb-2 text-xs font-semibold text-wl-text-subtle uppercase">
              Contributed Essentials
            </p>
            <div className="divide-y divide-wl-border rounded-xl border border-wl-border">
              {(donation.items || []).map((item) => (
                <div
                  key={item.resource_type}
                  className="flex items-center justify-between px-4 py-2.5"
                >
                  <span className="font-medium text-wl-navy">
                    {RESOURCE_LABELS[item.resource_type] || item.resource_type}
                  </span>
                  <span className="font-bold text-wl-navy tabular-nums">
                    {item.quantity} units
                  </span>
                </div>
              ))}
            </div>
          </div>

          {donation.note && (
            <div className="rounded-xl border border-wl-border bg-white p-4">
              <p className="text-xs font-semibold text-wl-text-subtle uppercase">
                Donation Note
              </p>
              <p className="mt-1 text-wl-text">{donation.note}</p>
            </div>
          )}
        </div>
      )}
    </Modal>
  )
}
