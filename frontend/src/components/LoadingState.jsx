import { Loader2 } from 'lucide-react'

/**
 * Accessible loading indicator supporting spinner, card skeleton, and table skeleton variants.
 */
export default function LoadingState({
  label = 'Loading...',
  variant = 'spinner',
  count = 3,
  className = '',
}) {
  if (variant === 'cards') {
    return (
      <div
        role="status"
        aria-live="polite"
        aria-label={label}
        className={[
          'grid gap-4 sm:grid-cols-2 lg:grid-cols-3',
          className,
        ]
          .filter(Boolean)
          .join(' ')}
      >
        {Array.from({ length: count }).map((_, index) => (
          <div
            key={index}
            className="rounded-2xl border border-wl-border bg-wl-card p-5 shadow-wl-card"
          >
            <div className="h-4 w-24 animate-pulse rounded bg-slate-200" />
            <div className="mt-3 h-8 w-16 animate-pulse rounded bg-slate-200" />
            <div className="mt-2 h-3 w-32 animate-pulse rounded bg-slate-100" />
          </div>
        ))}
        <span className="sr-only">{label}</span>
      </div>
    )
  }

  if (variant === 'table') {
    return (
      <div
        role="status"
        aria-live="polite"
        aria-label={label}
        className={[
          'rounded-2xl border border-wl-border bg-wl-card p-5 shadow-wl-card',
          className,
        ]
          .filter(Boolean)
          .join(' ')}
      >
        <div className="space-y-3">
          {Array.from({ length: count }).map((_, index) => (
            <div
              key={index}
              className="flex items-center justify-between gap-4 border-b border-wl-border/60 pb-3 last:border-b-0 last:pb-0"
            >
              <div className="h-4 w-1/4 animate-pulse rounded bg-slate-200" />
              <div className="h-4 w-1/3 animate-pulse rounded bg-slate-100" />
              <div className="h-5 w-20 animate-pulse rounded-full bg-slate-200" />
            </div>
          ))}
        </div>
        <span className="sr-only">{label}</span>
      </div>
    )
  }

  return (
    <div
      role="status"
      aria-live="polite"
      className={[
        'flex items-center justify-center gap-2.5 py-10 text-sm font-medium text-wl-text-muted',
        className,
      ]
        .filter(Boolean)
        .join(' ')}
    >
      <Loader2
        className="h-5 w-5 animate-spin text-wl-orange"
        aria-hidden="true"
      />
      <span>{label}</span>
    </div>
  )
}
