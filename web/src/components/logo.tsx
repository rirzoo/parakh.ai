import Link from "next/link";

// The emblem (the same drawing as app/icon.svg, cropped to the dots), then the name in wide caps.
export function Logo() {
  return (
    <Link href="/" className="flex items-center gap-2.5 rounded-sm text-on-dark" aria-label="parakh home">
      <svg width="22" height="22" viewBox="11 11 42 42" aria-hidden="true">
        <circle cx="20" cy="20" r="9" fill="#F7F7FC" />
        <circle cx="44" cy="20" r="9" fill="#747BFF" />
        <circle cx="20" cy="44" r="9" fill="#F7F7FC" />
        <circle cx="44" cy="44" r="9" fill="#F7F7FC" />
      </svg>
      <span className="text-[17px] font-display tracking-[0.22em]">PARAKH</span>
    </Link>
  );
}
