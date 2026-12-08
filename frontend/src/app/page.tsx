"use client";

import Link from "next/link";
import {
  Activity,
  ArrowRight,
  BarChart3,
  ClipboardList,
  FlaskConical,
  LayoutDashboard,
  MapPin,
  ShieldCheck,
  ShoppingBag,
} from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { ResearchDisclaimer } from "@/components/synthetic-badge";

export default function HomePage() {
  return (
    <AppShell
      title="STOCKALI — Local Commerce & Retail Intelligence"
      subtitle="Demand-aware local inventory, pickup fulfillment & F2 vs F0+ research"
      theme="operational"
    >
      <section className="bg-white p-6 rounded-xl border border-slate-200 space-y-4">
        <p className="text-xs uppercase tracking-widest text-blue-600 font-semibold">
          BTech CS (Data Science) Capstone · Demand-Aware Local Commerce
        </p>
        <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900">
          Capturing Unmet Demand Beyond Point-of-Sale History
        </h2>
        <p className="text-sm text-slate-600 leading-relaxed max-w-3xl">
          Traditional retail systems only record what customers bought. STOCKALI captures
          out-of-stock searches, notify-me requests, and unavailable pickup events—testing
          whether unmet-demand signals improve 7-day forecasting (F2 vs F0+).
        </p>
        <div className="flex flex-wrap gap-3 pt-1">
          <Link
            href="/marketplace"
            className="min-h-[44px] inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-semibold text-sm transition"
          >
            Browse Customer Marketplace <ArrowRight className="w-4 h-4" />
          </Link>
          <Link
            href="/dashboard"
            className="min-h-[44px] inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-semibold text-sm transition"
          >
            Open Retailer Dashboard
          </Link>
          <Link
            href="/research"
            className="min-h-[44px] inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-white hover:bg-slate-50 border border-slate-300 text-slate-800 font-semibold text-sm transition"
          >
            View F2 vs F0+ Research
          </Link>
        </div>
      </section>

      <section className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <Link
          href="/marketplace"
          className="bg-white p-5 rounded-xl border border-slate-200 hover:border-blue-400 transition space-y-2"
        >
          <ShoppingBag className="w-5 h-5 text-emerald-600" />
          <h3 className="font-semibold text-slate-900">Customer Marketplace</h3>
          <p className="text-xs text-slate-600">
            Browse local catalog items in INR, compare products, and check real-time PostGIS store stock.
          </p>
        </Link>

        <Link
          href="/shopping-lists"
          className="bg-white p-5 rounded-xl border border-slate-200 hover:border-blue-400 transition space-y-2"
        >
          <ClipboardList className="w-5 h-5 text-blue-600" />
          <h3 className="font-semibold text-slate-900">Shopping Lists &amp; Pickups</h3>
          <p className="text-xs text-slate-600">
            Build store pickup lists and submit them directly to local retailers for reservation.
          </p>
        </Link>

        <Link
          href="/map"
          className="bg-white p-5 rounded-xl border border-slate-200 hover:border-blue-400 transition space-y-2"
        >
          <MapPin className="w-5 h-5 text-blue-600" />
          <h3 className="font-semibold text-slate-900">Geospatial Store Map</h3>
          <p className="text-xs text-slate-600">
            PostGIS spatial radius filtering paired with interactive Leaflet stockout maps across India.
          </p>
        </Link>

        <Link
          href="/dashboard/sales-analytics"
          className="bg-white p-5 rounded-xl border border-slate-200 hover:border-blue-400 transition space-y-2"
        >
          <BarChart3 className="w-5 h-5 text-blue-600" />
          <h3 className="font-semibold text-slate-900">Sales &amp; Pickup Analytics</h3>
          <p className="text-xs text-slate-600">
            Track observed store INR revenue, 30-day sales trends, in-stock readiness, and pickup queues.
          </p>
        </Link>

        <Link
          href="/admin/workspace"
          className="bg-white p-5 rounded-xl border border-slate-200 hover:border-blue-400 transition space-y-2"
        >
          <LayoutDashboard className="w-5 h-5 text-emerald-600" />
          <h3 className="font-semibold text-slate-900">Admin &amp; Ops Workspace</h3>
          <p className="text-xs text-slate-600">
            Monitor inventory health, demand signals, alerts Kanban board, and F2 vs F0+ model metrics.
          </p>
        </Link>

        <Link
          href="/research"
          className="bg-white p-5 rounded-xl border border-slate-200 hover:border-blue-400 transition space-y-2"
        >
          <FlaskConical className="w-5 h-5 text-amber-600" />
          <h3 className="font-semibold text-slate-900">F0–F3 ML Evaluation</h3>
          <p className="text-xs text-slate-600">
            Rolling-origin validation comparing Seasonal Naïve, Croston, SBA, XGBoost, and LightGBM.
          </p>
        </Link>
      </section>

      <section className="bg-white p-5 rounded-xl border border-slate-200 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
            <ShieldCheck className="w-3.5 h-3.5 text-blue-600" />
            Demo Credentials (Password: <code className="text-blue-700 font-semibold">stockali123</code>)
          </div>
          <div className="flex flex-wrap gap-4 text-xs text-slate-700">
            <span><strong>Admin:</strong> <code>admin1</code></span>
            <span><strong>Retailer:</strong> <code>retailer1</code></span>
            <span><strong>Customer:</strong> <code>customer1</code></span>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Link
            href="/signals"
            className="min-h-[40px] inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Activity className="w-3.5 h-3.5 text-blue-600" /> Demand Signals
          </Link>
          <Link
            href="/login"
            className="min-h-[40px] inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold"
          >
            Sign In
          </Link>
        </div>
      </section>

      <ResearchDisclaimer />
    </AppShell>
  );
}
