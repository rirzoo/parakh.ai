import type { Metadata, Viewport } from "next";
import { Inter } from "next/font/google";
import { Suspense } from "react";
import { BudgetMeter } from "@/components/budget-meter";
import { Nav } from "@/components/nav";
import { Footer } from "@/components/footer";
import "./globals.css";

// Inter is DESIGN.md's open substitute for Mercury's arcadia. Variable, so the 360/420/480 weights all work.
const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });

export const metadata: Metadata = {
  title: { default: "parakh: every number, with its source", template: "%s · parakh" },
  description:
    "Ask about India's listed companies. Answers from annual reports and exchange filings, every claim cited to the page.",
  openGraph: { siteName: "parakh", type: "website" },
};

export const viewport: Viewport = { themeColor: "#171721" };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en-IN" className={inter.variable}>
      <body className="flex min-h-dvh flex-col">
        {/* The meter is live data, so it streams in; every page around it stays prerendered. */}
        <Nav
          budget={
            <Suspense>
              <BudgetMeter />
            </Suspense>
          }
        />
        <div className="flex-1">{children}</div>
        <Footer />
      </body>
    </html>
  );
}
