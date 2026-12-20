import { Loader2 } from 'lucide-react'

const VARIANTS = {
  primary:
    'bg-wl-navy text-white border border-transparent hover:bg-wl-navy-secondary active:bg-wl-navy-hover shadow-xs',
  accent:
    'bg-wl-orange text-white border border-transparent hover:bg-wl-orange-hover active:bg-[#C24E0E] shadow-xs',
  secondary:
    'bg-wl-bg-subtle text-wl-navy border border-wl-border hover:bg-slate-200/80 active:bg-slate-200',
  outline:
    'bg-white text-wl-navy border border-wl-border-strong hover:bg-slate-50 hover:border-slate-400 active:bg-slate-100',
  ghost:
    'bg-transparent text-wl-text-muted border border-transparent hover:bg-slate-100 hover:text-wl-navy active:bg-slate-200/70',
  danger:
    'bg-red-600 text-white border border-transparent hover:bg-red-700 active:bg-red-800 shadow-xs',
}

const SIZES = {
  sm: 'h-8 px-3 text-xs gap-1.5 rounded-lg',
  md: 'h-10 px-4 text-sm gap-2 rounded-xl',
  lg: 'h-11 px-5 text-sm gap-2 rounded-xl',
}

/**
 * Reusable action button with consistent WarmLink variants, loading state, and accessibility.
 */
export default function Button({
  variant = 'primary',
  size = 'md',
  type = 'button',
  loading = false,
  disabled = false,
  fullWidth = false,
  icon: Icon = null,
  iconRight: IconRight = null,
  className = '',
  children,
  ...props
}) {
  const isDisabled = disabled || loading

  return (
    <button
      type={type}
      disabled={isDisabled}
      aria-busy={loading || undefined}
      className={[
        'inline-flex items-center justify-center font-medium transition-colors duration-150',
        'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-wl-orange focus-visible:ring-offset-2',
        'disabled:pointer-events-none disabled:opacity-55',
        VARIANTS[variant] ?? VARIANTS.primary,
        SIZES[size] ?? SIZES.md,
        fullWidth ? 'w-full' : '',
        className,
      ]
        .filter(Boolean)
        .join(' ')}
      {...props}
    >
      {loading ? (
        <Loader2 className="h-4 w-4 shrink-0 animate-spin" aria-hidden="true" />
      ) : (
        Icon && <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
      )}
      {children}
      {!loading && IconRight && (
        <IconRight className="h-4 w-4 shrink-0" aria-hidden="true" />
      )}
    </button>
  )
}
