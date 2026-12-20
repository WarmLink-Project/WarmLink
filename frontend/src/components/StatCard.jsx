const TONES = {
  navy: {
    iconWrap: 'bg-slate-100 text-wl-navy',
    value: 'text-wl-navy',
  },
  orange: {
    iconWrap: 'bg-wl-orange-soft text-wl-orange',
    value: 'text-wl-navy',
  },
  success: {
    iconWrap: 'bg-wl-success-bg text-wl-success',
    value: 'text-wl-navy',
  },
  warning: {
    iconWrap: 'bg-amber-50 text-amber-700',
    value: 'text-wl-navy',
  },
  neutral: {
    iconWrap: 'bg-slate-100 text-wl-text-muted',
    value: 'text-wl-navy',
  },
}

/**
 * KPI metric card for dashboards and analytics summaries.
 */
export default function StatCard({
  label,
  value,
  hint,
  icon: Icon = null,
  tone = 'navy',
  loading = false,
  className = '',
}) {
  const palette = TONES[tone] ?? TONES.navy

  return (
    <div
      className={[
        'rounded-2xl border border-wl-border bg-wl-card p-5 shadow-wl-card',
        className,
      ]
        .filter(Boolean)
        .join(' ')}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-sm font-medium text-wl-text-muted">{label}</p>
          {loading ? (
            <div
              className="mt-2.5 h-8 w-20 animate-pulse rounded-lg bg-slate-200"
              aria-hidden="true"
            />
          ) : (
            <p
              className={`mt-2 text-2xl font-bold tracking-tight sm:text-3xl ${palette.value}`}
            >
              {value}
            </p>
          )}
          {hint && <p className="mt-1 text-xs text-wl-text-subtle">{hint}</p>}
        </div>

        {Icon && (
          <div
            className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${palette.iconWrap}`}
            aria-hidden="true"
          >
            <Icon className="h-5 w-5" />
          </div>
        )}
      </div>
    </div>
  )
}
