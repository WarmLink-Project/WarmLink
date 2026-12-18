import { Inbox } from 'lucide-react'

/**
 * Friendly empty-state placeholder for tables, lists, and dashboard sections.
 */
export default function EmptyState({
  icon: Icon = Inbox,
  title = 'Nothing here yet',
  description,
  action,
  compact = false,
  className = '',
}) {
  return (
    <div
      className={[
        'flex flex-col items-center justify-center rounded-2xl border border-dashed border-wl-border-strong bg-wl-card text-center',
        compact ? 'px-4 py-8' : 'px-6 py-12',
        className,
      ]
        .filter(Boolean)
        .join(' ')}
    >
      <div
        className="flex h-12 w-12 items-center justify-center rounded-2xl bg-wl-bg-subtle text-wl-navy"
        aria-hidden="true"
      >
        <Icon className="h-6 w-6" />
      </div>

      <h3 className="mt-4 text-base font-semibold text-wl-navy">{title}</h3>

      {description && (
        <p className="mt-1.5 max-w-sm text-sm text-wl-text-muted">
          {description}
        </p>
      )}

      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}
