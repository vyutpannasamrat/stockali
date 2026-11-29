import Link from "next/link";
import { ArrowRight, BarChart3, FlaskConical, MapPin, ShoppingBag } from "lucide-react";
import { ResearchDisclaimer, SyntheticBadge } from "@/components/synthetic-badge";

export default function HomePage() {
  return (
    <main className="min-h-screen bg-gradient-to-b from-slate-950 via-slate-900 to-slate-950 text-slate-100">
      <div className="max-w-5xl mx-auto px-6 py-16 space-y-12">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <BarChart3 className="w-7 h-7 text-blue-400" />
            <span className="text-xl font-bold tracking-tight">STOCKALI</span>
          </div>
          <div className="flex items-center gap-3">
            <SyntheticBadge />
            <Link
              href="/login"
              className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-sm font-medium text-white"
            >
              Sign In
            </Link>
          </div>
        </div>

        <section className="space-y-5 max-w-3xl">
          <p className="text-xs uppercase tracking-widest text-blue-400 font-semibold">
            BTech CS (Data Science) Capstone · Demand-Aware Local Commerce
          </p>
          <h1 className="text-4xl sm:text-5xl font-bold tracking-tight text-white leading-tight">
            Capturing Unmet Demand Beyond Point-of-Sale History
          </h1>
          <p className="text-lg text-slate-300 leading-relaxed">
            Traditional retail systems only record what customers bought. STOCKALI captures
            out-of-stock searches, notify-me requests, and unavailable pickup events—testing
            whether unmet-demand signals improve 7-day forecasting (F2 vs F0+).
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link
              href="/dashboard"
              className="inline-flex items-center gap-2 px-5 py-3 rounded-lg bg-blue-600 hover:bg-blue-500 font-medium text-sm"
            >
              Open Retailer Dashboard <ArrowRight className="w-4 h-4" />
            </Link>
            <Link
              href="/marketplace"
              className="inline-flex items-center gap-2 px-5 py-3 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 font-medium text-sm"
            >
              Browse Customer Marketplace
            </Link>
            <Link
              href="/research"
              className="inline-flex items-center gap-2 px-5 py-3 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 font-medium text-sm"
            >
              View F2 vs F0+ Research
            </Link>
          </div>
        </section>

        <section className="grid sm:grid-cols-3 gap-5">
          <Link
            href="/marketplace"
            className="p-5 rounded-xl bg-slate-900/80 border border-slate-800 hover:border-blue-500/50 transition space-y-2"
          >
            <ShoppingBag className="w-6 h-6 text-emerald-400" />
            <h2 className="font-semibold text-white">Customer Discovery</h2>
            <p className="text-xs text-slate-400">
              Search local products, check nearby PostGIS store stock, and submit notify-me
              restock requests when items are out of stock.
            </p>
          </Link>
          <Link
            href="/map"
            className="p-5 rounded-xl bg-slate-900/80 border border-slate-800 hover:border-blue-500/50 transition space-y-2"
          >
            <MapPin className="w-6 h-6 text-blue-400" />
            <h2 className="font-semibold text-white">Geospatial Intelligence</h2>
            <p className="text-xs text-slate-400">
              PostGIS spatial radius filtering paired with interactive Leaflet stockout maps
              across demo retail locations.
            </p>
          </Link>
          <Link
            href="/research"
            className="p-5 rounded-xl bg-slate-900/80 border border-slate-800 hover:border-blue-500/50 transition space-y-2"
          >
            <FlaskConical className="w-6 h-6 text-amber-400" />
            <h2 className="font-semibold text-white">F0–F3 ML Evaluation</h2>
            <p className="text-xs text-slate-400">
              Rolling-origin validation comparing Seasonal Naïve, Croston, SBA, XGBoost, and
              LightGBM with WAPE and MASE metrics.
            </p>
          </Link>
        </section>

        <section className="p-5 rounded-xl bg-slate-900/70 border border-slate-800 space-y-2">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Demo Credentials (Password: <code className="text-blue-300">stockali123</code>)
          </div>
          <div className="flex flex-wrap gap-4 text-xs text-slate-300">
            <span><strong>Admin:</strong> <code>admin1</code></span>
            <span><strong>Retailer:</strong> <code>retailer1</code></span>
            <span><strong>Customer:</strong> <code>customer1</code></span>
          </div>
        </section>

        <ResearchDisclaimer />
      </div>
    </main>
  );
}
