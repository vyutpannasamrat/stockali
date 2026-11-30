import type { Metadata } from "next";
import "./globals.css";
import { I18nProvider } from "@/lib/i18n";

export const metadata: Metadata = {
  title: "STOCKALI — Local Commerce & Retail Intelligence",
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
      <body className="font-sans antialiased">
        <I18nProvider>{children}</I18nProvider>
      </body>
    </html>
  );
}
