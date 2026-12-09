interface BrandMarkProps {
  className?: string;
}

/**
 * Financial growth logo: three ascending vertical bars with a diagonal upward-right arrow.
 * Colors follow the active theme accent while retaining a subtle dual-tone growth feel.
 */
export function BrandMark({ className = "h-7 w-7" }: BrandMarkProps) {
  return (
    <svg viewBox="0 0 32 32" fill="none" className={className} aria-hidden="true">
      <rect x="4" y="19" width="4.5" height="9" rx="1.2" fill="var(--theme-accent)" opacity="0.72" />
      <rect x="11.5" y="14" width="4.5" height="14" rx="1.2" fill="var(--theme-accent)" opacity="0.9" />
      <rect x="19" y="9" width="4.5" height="19" rx="1.2" fill="#22D06B" />
      <path
        d="M4.5 14.5 L14 8.5 L18.5 11.5 L26.5 4.5"
        stroke="var(--theme-accent)"
        strokeWidth="2.3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M21.5 4.2 H26.8 V9.5"
        stroke="var(--theme-accent)"
        strokeWidth="2.3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
