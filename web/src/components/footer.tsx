import Link from "next/link";
import { Logo } from "@/components/logo";

export function Footer() {
  return (
    <footer className="bg-night text-on-dark">
      <div className="wrap grid gap-10 py-16 md:grid-cols-[1fr_auto_auto] md:gap-20">
        <div className="flex flex-col gap-4">
          <Logo />
          <p className="max-w-xs text-body text-fog">Every number, with its source.</p>
        </div>
        <FooterColumn title="Product" links={[["Ask", "/ask"], ["Coverage", "/coverage"], ["Evals", "/evals"]]} />
        <FooterColumn title="Project" links={[["GitHub", "https://github.com/rirzoo/parakh.ai"]]} />
      </div>
      <div className="wrap">
        <p className="border-t border-white/10 py-8 text-legal text-fog/80">
          parakh reports what company filings say. It does not give investment advice. Filings are downloaded from
          BSE. parakh is not affiliated with BSE, NSE or any company shown.
        </p>
      </div>
    </footer>
  );
}

function FooterColumn({ title, links }: { title: string; links: [string, string][] }) {
  return (
    <div className="flex flex-col gap-3">
      <h2 className="text-eyebrow font-medium text-on-dark">{title}</h2>
      <ul className="flex flex-col gap-2.5">
        {links.map(([label, href]) => (
          <li key={href}>
            <Link href={href} className="rounded-xs text-ui-sm text-fog transition-colors hover:text-on-dark">
              {label}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
