import Link from "next/link";

// Wordmark: a touchstone streak inside a ring, then the name in wide caps (Mercury sets its own name the same way).
export function Logo() {
  return (
    <Link href="/" className="flex items-center gap-2.5 rounded-sm text-on-dark" aria-label="parakh home">
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <circle cx="12" cy="12" r="10.5" stroke="currentColor" strokeWidth="1.5" />
        <path d="M7.5 15.5 16.5 8.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        <circle cx="16.5" cy="8.5" r="1.6" fill="var(--color-periwinkle)" />
      </svg>
      <span className="text-[17px] font-display tracking-[0.22em]">PARAKH</span>
    </Link>
  );
}
