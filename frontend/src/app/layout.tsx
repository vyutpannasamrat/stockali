import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "STOCKALI — Retail Intelligence Platform",
  description:
    "Demand-Aware Local Commerce & Retail Intelligence Platform. " +
    "All forecasting results are based on synthetically generated data.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="font-sans antialiased">{children}</body>
    </html>
  );
}
