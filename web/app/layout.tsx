import type { Metadata } from "next";
import { Footer } from "@/components/Footer";
import { Header } from "@/components/Header";
import { SummaryStrip } from "@/components/SummaryStrip";
import { TabNav } from "@/components/TabNav";
import "./globals.css";

export const metadata: Metadata = {
  title: "Repeat-booking discovery engine",
  description:
    "Public-data research into why home-service customers in India do or do not book again within 90 days.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <Header />
        <SummaryStrip />
        <TabNav />
        <main className="page">
          <div className="container">{children}</div>
        </main>
        <Footer />
      </body>
    </html>
  );
}
