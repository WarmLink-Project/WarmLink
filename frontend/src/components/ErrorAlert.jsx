import { AlertCircle, RotateCw, X } from 'lucide-react'
import Button from './Button'

/**
 * Accessible inline error banner with optional retry and dismiss actions.
 */
export default function ErrorAlert({
  title = 'Something went wrong',
  message,
  onRetry,
  onDismiss,
  className = '',
}) {
  if (!message) return null

  return (
    <div
      role="alert"
      className={[
        'flex flex-col gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900 sm:flex-row sm:items-start sm:justify-between',
        className,
      ]
        .filter(Boolean)
        .join(' ')}
    >
      <div className="flex items-start gap-3">
        <AlertCircle
          className="mt-0.5 h-5 w-5 shrink-0 text-red-600"
          aria-hidden="true"
        />
        <div className="min-w-0">
          {title && <p className="font-semibold text-red-900">{title}</p>}
          <p className="mt-0.5 text-red-800">{message}</p>
        </div>
      </div>

      {(onRetry || onDismiss) && (
        <div className="flex shrink-0 items-center gap-2 self-end sm:self-center">
          {onRetry && (
            <Button
              variant="outline"
              size="sm"
              icon={RotateCw}
              onClick={onRetry}
              className="border-red-300 bg-white text-red-800 hover:bg-red-100"
            >
              Retry
            </Button>
          )}
          {onDismiss && (
            <button
              type="button"
              onClick={onDismiss}
              aria-label="Dismiss error"
              className="rounded-lg p-1.5 text-red-700 transition-colors hover:bg-red-100"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          )}
        </div>
      )}
    </div>
  )
}
