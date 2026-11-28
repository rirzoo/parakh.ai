"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense } from "react";
import { Menu } from "lucide-react";
import { Logo } from "@/components/logo";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";

const links = [
  { href: "/ask", label: "Ask" },
  { href: "/coverage", label: "Coverage" },
  { href: "/evals", label: "Evals" },
];

const linkClass =
  "flex h-10 items-center rounded-pill px-5 text-ui font-ui text-on-dark/80 transition-colors hover:bg-white/8 hover:text-on-dark aria-[current=page]:text-on-dark aria-[current=page]:bg-white/8";

function Links({ path, className }: { path: string | null; className: string }) {
  return (
    <ul className={className}>
      {links.map((l) => (
        <li key={l.href}>
          <Link href={l.href} className={linkClass} aria-current={path === l.href ? "page" : undefined}>
            {l.label}
          </Link>
        </li>
      ))}
    </ul>
  );
}

function CurrentLinks({ className }: { className: string }) {
  return <Links path={usePathname()} className={className} />;
}

/** The links, marking the current page. On a route whose path isn't known until a request (/traces/[id]) the
 *  pathname can't be read while prerendering, so the links render unmarked first and the mark streams in. */
function NavLinks({ className }: { className: string }) {
  return (
    <Suspense fallback={<Links path={null} className={className} />}>
      <CurrentLinks className={className} />
    </Suspense>
  );
}

/** `budget`: the demo budget meter, a server component the layout passes in (a client component can't fetch it). */
export function Nav({ budget }: { budget?: React.ReactNode }) {
  return (
    <header className="sticky top-0 z-40 bg-night">
      <nav className="wrap flex h-[72px] items-center gap-4" aria-label="Main">
        <Logo />
        <NavLinks className="ml-6 hidden items-center gap-1 md:flex" />
        <div className="ml-auto flex items-center gap-5">
          {budget}
          <Link
            href="/ask"
            className="flex h-10 items-center rounded-xl bg-primary px-5 text-ui font-ui text-on-primary transition-colors hover:bg-[#4458e0]"
          >
            Ask parakh
          </Link>
        </div>
        <Sheet>
          <SheetTrigger
            className="flex size-10 items-center justify-center rounded-full text-on-dark hover:bg-white/8 md:hidden"
            aria-label="Open menu"
          >
            <Menu className="size-5" />
          </SheetTrigger>
          <SheetContent side="top" className="border-none bg-night px-4 pt-20 pb-8 text-on-dark">
            <SheetTitle className="sr-only">Menu</SheetTitle>
            <NavLinks className="flex flex-col gap-1" />
          </SheetContent>
        </Sheet>
      </nav>
    </header>
  );
}
