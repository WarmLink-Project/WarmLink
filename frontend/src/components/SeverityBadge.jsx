import { AlertTriangle } from 'lucide-react'
import { SEVERITY } from '../constants/enums'

const SEVERITY_STYLES = {
  [SEVERITY.CRITICAL]: {
    badge: 'bg-red-50 text-red-800 border-red-200',
    dot: 'bg-red-600',
    label: 'Critical',
  },
  [SEVERITY.HIGH]: {
    badge: 'bg-wl-orange-soft text-[#C24E0E] border-orange-200',
    dot: 'bg-wl-orange',
    label: 'High',
  },
  [SEVERITY.MEDIUM]: {
    badge: 'bg-amber-50 text-amber-800 border-amber-200',
    dot: 'bg-amber-500',
    label: 'Medium',
  },
  [SEVERITY.LOW]: {
    badge: 'bg-slate-100 text-slate-700 border-slate-200',
    dot: 'bg-slate-400',
    label: 'Low',
  },
}

/**
 * Pill badge indicating request urgency / severity level.
 */
export default function SeverityBadge({ severity, className = '' }) {
  const config = SEVERITY_STYLES[severity] ?? {
    badge: 'bg-slate-100 text-slate-700 border-slate-200',
    dot: 'bg-slate-400',
    label: String(severity || 'Unknown'),
  }

  return (
    <span
      className={[
        'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap',
        config.badge,
        className,
      ]
        .filter(Boolean)
        .join(' ')}
    >
      {severity === SEVERITY.CRITICAL ? (
        <AlertTriangle className="h-3 w-3 shrink-0" aria-hidden="true" />
      ) : (
        <span
          className={`h-1.5 w-1.5 rounded-full ${config.dot}`}
          aria-hidden="true"
        />
      )}
      {config.label}
    </span>
  )
}
