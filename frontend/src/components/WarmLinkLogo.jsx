/**
 * WarmLink brand mark (folded blanket, warm orange heart, snowflake) + optional wordmark.
 */
export default function WarmLinkLogo({
  size = 'md',
  tone = 'light',
  showWordmark = true,
  className = '',
}) {
  const iconSizes = {
    sm: 'h-7 w-7',
    md: 'h-9 w-9',
    lg: 'h-11 w-11',
  }

  const textSizes = {
    sm: 'text-lg',
    md: 'text-xl',
    lg: 'text-2xl',
  }

  const primaryFill = tone === 'dark' ? '#FFFFFF' : '#0B2545'
  const wordmarkPrimary = tone === 'dark' ? 'text-white' : 'text-wl-navy'

  return (
    <span
      className={['inline-flex items-center gap-2.5 select-none', className]
        .filter(Boolean)
        .join(' ')}
    >
      <svg
        viewBox="0 0 64 56"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className={`${iconSizes[size] ?? iconSizes.md} shrink-0`}
        aria-hidden="true"
      >
        {/* Warm orange heart */}
        <path
          d="M27.5 14.5C24.8 10.6 18.6 11.2 16.8 15.6C15.1 19.7 17.8 24.4 27.5 30.8C37.2 24.4 39.9 19.7 38.2 15.6C36.4 11.2 30.2 10.6 27.5 14.5Z"
          fill="#F26B1D"
        />
        {/* Snowflake */}
        <g stroke={primaryFill} strokeWidth="2.2" strokeLinecap="round">
          <line x1="49" y1="6" x2="49" y2="20" />
          <line x1="42.9" y1="9.5" x2="55.1" y2="16.5" />
          <line x1="55.1" y1="9.5" x2="42.9" y2="16.5" />
        </g>
        {/* Folded blanket */}
        <path
          d="M12 31C12 27.7 14.7 25 18 25H44C48.4 25 52 28.6 52 33C52 37.4 48.4 41 44 41H17C14.2 41 12 43.2 12 46C12 48.8 14.2 51 17 51H46"
          stroke={primaryFill}
          strokeWidth="4.2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d="M17 33H42"
          stroke={primaryFill}
          strokeWidth="3.2"
          strokeLinecap="round"
        />
        {/* Blanket fringe */}
        <g stroke={primaryFill} strokeWidth="2.6" strokeLinecap="round">
          <line x1="46" y1="45" x2="49" y2="50" />
          <line x1="51" y1="44" x2="54" y2="49" />
          <line x1="55.5" y1="42.5" x2="58.5" y2="47" />
        </g>
      </svg>

      {showWordmark && (
        <span
          className={`font-bold tracking-tight ${textSizes[size] ?? textSizes.md}`}
        >
          <span className={wordmarkPrimary}>Warm</span>
          <span className="text-wl-orange">Link</span>
        </span>
      )}
    </span>
  )
}
