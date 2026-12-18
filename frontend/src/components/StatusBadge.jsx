import {
  ALLOCATION_STATUS,
  DELIVERY_STATUS,
  DONATION_STATUS,
  REQUEST_STATUS,
} from '../constants/enums'

const STATUS_STYLES = {
  [REQUEST_STATUS.PENDING_VERIFICATION]: {
    badge: 'bg-amber-50 text-amber-800 border-amber-200',
    dot: 'bg-amber-500',
    label: 'Pending',
  },
  [REQUEST_STATUS.APPROVED]: {
    badge: 'bg-sky-50 text-sky-800 border-sky-200',
    dot: 'bg-sky-500',
    label: 'Approved',
  },
  [REQUEST_STATUS.ALLOCATED]: {
    badge: 'bg-sky-50 text-wl-navy border-sky-200',
    dot: 'bg-wl-navy',
    label: 'Allocated',
  },
  [REQUEST_STATUS.PARTIALLY_FULFILLED]: {
    badge: 'bg-wl-orange-soft text-[#C24E0E] border-orange-200',
    dot: 'bg-wl-orange',
    label: 'Partially fulfilled',
  },
  [REQUEST_STATUS.FULFILLED]: {
    badge: 'bg-wl-success-bg text-wl-success border-wl-success-border',
    dot: 'bg-emerald-600',
    label: 'Fulfilled',
  },
  [REQUEST_STATUS.COMPLETED]: {
    badge: 'bg-wl-success-bg text-wl-success border-wl-success-border',
    dot: 'bg-emerald-600',
    label: 'Completed',
  },
  [REQUEST_STATUS.REJECTED]: {
    badge: 'bg-red-50 text-red-800 border-red-200',
    dot: 'bg-red-500',
    label: 'Rejected',
  },
  [DELIVERY_STATUS.ASSIGNED]: {
    badge: 'bg-slate-100 text-slate-700 border-slate-200',
    dot: 'bg-slate-500',
    label: 'Assigned',
  },
  [DELIVERY_STATUS.ACCEPTED]: {
    badge: 'bg-sky-50 text-sky-800 border-sky-200',
    dot: 'bg-sky-500',
    label: 'Accepted',
  },
  [DELIVERY_STATUS.PICKED_UP]: {
    badge: 'bg-sky-50 text-wl-navy border-sky-200',
    dot: 'bg-wl-navy',
    label: 'Picked up',
  },
  [DELIVERY_STATUS.IN_TRANSIT]: {
    badge: 'bg-wl-orange-soft text-[#C24E0E] border-orange-200',
    dot: 'bg-wl-orange',
    label: 'In transit',
  },
  [DELIVERY_STATUS.DELIVERED]: {
    badge: 'bg-wl-success-bg text-wl-success border-wl-success-border',
    dot: 'bg-emerald-600',
    label: 'Delivered',
  },
  [DONATION_STATUS.RECEIVED]: {
    badge: 'bg-wl-success-bg text-wl-success border-wl-success-border',
    dot: 'bg-emerald-600',
    label: 'Received',
  },
  [ALLOCATION_STATUS.COMMITTED]: {
    badge: 'bg-wl-success-bg text-wl-success border-wl-success-border',
    dot: 'bg-emerald-600',
    label: 'Committed',
  },
}

const formatFallback = (value) =>
  String(value || '')
    .replaceAll('_', ' ')
    .toLowerCase()
    .replace(/^./, (c) => c.toUpperCase())

/**
 * Pill badge for request, delivery, donation, and allocation statuses.
 */
export default function StatusBadge({ status, label, className = '' }) {
  const config = STATUS_STYLES[status] ?? {
    badge: 'bg-slate-100 text-slate-700 border-slate-200',
    dot: 'bg-slate-400',
    label: formatFallback(status),
  }

  return (
    <span
      className={[
        'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap',
        config.badge,
        className,
      ]
        .filter(Boolean)
        .join(' ')}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${config.dot}`}
        aria-hidden="true"
      />
      {label ?? config.label}
    </span>
  )
}
