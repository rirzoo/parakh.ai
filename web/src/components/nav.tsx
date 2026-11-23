"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu } from "lucide-react";
import { Logo } from "@/components/logo";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";

const links = [
  { href: "/ask", label: "Ask" },
  { href: "/coverage", label: "Coverage" },
];

export function Nav() {
  const path = usePathname();
  const linkClass =
    "flex h-10 items-center rounded-pill px-5 text-ui font-ui text-on-dark/80 transition-colors hover:bg-white/8 hover:text-on-dark aria-[current=page]:text-on-dark aria-[current=page]:bg-white/8";

  return (
    <header className="sticky top-0 z-40 bg-night">
      <nav className="wrap flex h-[72px] items-center gap-4" aria-label="Main">
        <Logo />
        <ul className="ml-6 hidden items-center gap-1 md:flex">
          {links.map((l) => (
            <li key={l.href}>
              <Link href={l.href} className={linkClass} aria-current={path === l.href ? "page" : undefined}>
                {l.label}
              </Link>
            </li>
          ))}
        </ul>
        <Link
          href="/ask"
          className="ml-auto flex h-10 items-center rounded-xl bg-primary px-5 text-ui font-ui text-on-primary transition-colors hover:bg-[#4458e0]"
        >
          Ask parakh
        </Link>
        <Sheet>
          <SheetTrigger
            className="flex size-10 items-center justify-center rounded-full text-on-dark hover:bg-white/8 md:hidden"
            aria-label="Open menu"
          >
            <Menu className="size-5" />
          </SheetTrigger>
          <SheetContent side="top" className="border-none bg-night px-4 pt-20 pb-8 text-on-dark">
            <SheetTitle className="sr-only">Menu</SheetTitle>
            <ul className="flex flex-col gap-1">
              {links.map((l) => (
                <li key={l.href}>
                  <Link href={l.href} className={linkClass} aria-current={path === l.href ? "page" : undefined}>
                    {l.label}
                  </Link>
                </li>
              ))}
            </ul>
          </SheetContent>
        </Sheet>
      </nav>
    </header>
  );
}
