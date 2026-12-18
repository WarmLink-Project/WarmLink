/**
 * Consistent responsive page header with optional eyebrow, subtitle, and right-aligned actions.
 */
export default function PageHeader({
  eyebrow,
  title,
  description,
  actions,
  className = '',
}) {
  return (
    <div
      className={[
        'flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between',
        className,
      ]
        .filter(Boolean)
        .join(' ')}
    >
      <div className="min-w-0">
        {eyebrow && (
          <div className="mb-1 text-xs font-semibold tracking-wide text-wl-orange uppercase">
            {eyebrow}
          </div>
        )}
        <h1 className="text-2xl font-bold tracking-tight text-wl-navy sm:text-3xl">
          {title}
        </h1>
        {description && (
          <p className="mt-1 text-sm text-wl-text-muted sm:text-base">
            {description}
          </p>
        )}
      </div>

      {actions && (
        <div className="flex shrink-0 flex-wrap items-center gap-2.5">
          {actions}
        </div>
      )}
    </div>
  )
}
