const PADDINGS = {
  none: '',
  sm: 'p-4',
  md: 'p-5 sm:p-6',
  lg: 'p-6 sm:p-8',
}

/**
 * Pure white surface card with subtle cool-grey border and optional header/footer slots.
 */
export default function Card({
  as: Component = 'div',
  title,
  subtitle,
  action,
  footer,
  padding = 'md',
  interactive = false,
  className = '',
  children,
  ...props
}) {
  const hasHeader = Boolean(title || subtitle || action)

  return (
    <Component
      className={[
        'rounded-2xl border border-wl-border bg-wl-card shadow-wl-card',
        interactive
          ? 'transition-all duration-150 hover:border-wl-border-strong hover:shadow-wl-card-hover'
          : '',
        PADDINGS[padding] ?? PADDINGS.md,
        className,
      ]
        .filter(Boolean)
        .join(' ')}
      {...props}
    >
      {hasHeader && (
        <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            {title && (
              <h2 className="text-base font-semibold text-wl-navy sm:text-lg">
                {title}
              </h2>
            )}
            {subtitle && (
              <p className="mt-0.5 text-sm text-wl-text-subtle">{subtitle}</p>
            )}
          </div>
          {action && <div className="shrink-0">{action}</div>}
        </div>
      )}

      {children}

      {footer && (
        <div className="mt-5 border-t border-wl-border pt-4">{footer}</div>
      )}
    </Component>
  )
}
