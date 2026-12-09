/** Original roundel: a ring cut by a signal trace. */
export function Roundel({ size = 34 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 34 34" role="img" aria-label="Signal">
      <circle cx="17" cy="17" r="12.5" fill="none" stroke="currentColor" strokeWidth="3.4" />
      <path d="M1 17h9.5l3-6.5 4.5 13 3.5-6.5H33" fill="none" stroke="var(--brand)" strokeWidth="3.2" strokeLinejoin="miter" />
    </svg>
  )
}
