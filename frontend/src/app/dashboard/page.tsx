"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Boxes,
  DollarSign,
  Package,
  Radio,
  TrendingUp,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/layout/AppShell";
import { ResearchDisclaimer } from "@/components/synthetic-badge";
import { getDashboard, getStockoutAlerts, getStores } from "@/lib/api";

export default function DashboardPage() {
  const [stores, setStores] = useState<any[]>([]);
  const [storeId, setStoreId] = useState<string>("");
  const [dash, setDash] = useState<any>(null);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  async function load(sid?: string) {
    setLoading(true);
    try {
      const [d, a, st] = await Promise.all([
        getDashboard(sid || undefined),
        getStockoutAlerts(sid || undefined),
        stores.length ? Promise.resolve(stores) : getStores(),
      ]);
      setDash(d);
      setAlerts(a);
      if (!stores.length) setStores(st);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  const k = dash?.kpis;

  return (
    <AppShell
      title="Retailer Intelligence Dashboard"
      subtitle="Live inventory health, observed sales, unmet-demand signals, and 7-day forecasts"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 bg-white p-4 rounded-xl border border-slate-200">
        <div className="text-sm font-medium text-slate-700">Scope Filter</div>
        <select
          value={storeId}
          onChange={(e) => {
            setStoreId(e.target.value);
            load(e.target.value);
          }}
          className="px-3 py-1.5 rounded-lg border border-slate-300 text-sm bg-white"
        >
          <option value="">All Stores (Network-Wide)</option>
          {stores.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name} ({s.region})
            </option>
          ))}
        </select>
      </div>

      {loading || !k ? (
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-28 rounded-xl bg-slate-200 animate-pulse" />
          ))}
        </div>
      ) : (
        <>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <KpiCard
              icon={<Package className="w-5 h-5 text-blue-600" />}
              label="Total Products"
              value={String(k.total_products)}
              sub={`${k.total_stores} monitored stores`}
            />
            <KpiCard
              icon={<DollarSign className="w-5 h-5 text-emerald-600" />}
              label="Inventory Cost Value"
              value={`₹${Number(k.inventory_value).toLocaleString()}`}
              sub={`7d revenue: ₹${Number(k.weekly_revenue).toLocaleString()}`}
            />
            <KpiCard
              icon={<Boxes className="w-5 h-5 text-indigo-600" />}
              label="Observed Weekly Sales"
              value={`${k.weekly_sales_units} units`}
              sub={`Latest day: ${k.daily_sales_units} units`}
            />
            <KpiCard
              icon={<TrendingUp className="w-5 h-5 text-violet-600" />}
              label="7d Forecasted Demand (F2)"
              value={`${k.forecasted_demand_7d} units`}
              sub="Estimated demand (LightGBM F2)"
            />
            <KpiCard
              icon={<AlertTriangle className="w-5 h-5 text-amber-600" />}
              label="Low-Stock SKUs"
              value={String(k.low_stock_products)}
              sub="At or below reorder point"
            />
            <KpiCard
              icon={<AlertTriangle className="w-5 h-5 text-red-600" />}
              label="Stock-Out SKUs"
              value={String(k.stockout_products)}
              sub="Zero units on hand"
            />
            <KpiCard
              icon={<Radio className="w-5 h-5 text-rose-600" />}
              label="Unmet Demand Signals (7d)"
              value={String(k.unmet_demand_signals_7d)}
              sub="OOS searches + notify-me + pickup"
            />
            <div className="bg-blue-600 text-white p-5 rounded-xl flex flex-col justify-between">
              <div className="text-xs uppercase tracking-wider opacity-80">Next Action</div>
              <div className="font-semibold text-sm">Review Replenishment Orders</div>
              <Link href="/replenishment" className="text-xs underline font-medium">
                Open Replenishment Engine →
              </Link>
            </div>
          </div>

          {/* 30-day Observed Sales Chart */}
          <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-slate-900">
                30-Day Observed Sales Trend (Units Sold)
              </h2>
              <span className="text-xs text-slate-500">Strictly observed sales (censored by stock)</span>
            </div>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={dash.sales_trend_30d}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Area
                    type="monotone"
                    dataKey="observed_sales"
                    stroke="#2563eb"
                    fill="#bfdbfe"
                    name="Observed Sales"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Stockout Alerts */}
          <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-slate-900">Top Stock-Out &amp; Low-Stock Alerts</h2>
              <Link href="/inventory" className="text-xs text-blue-600 font-medium hover:underline">
                Manage Inventory →
              </Link>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-xs text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="py-2">Store</th>
                    <th className="py-2">Product</th>
                    <th className="py-2">SKU</th>
                    <th className="py-2 text-right">Stock</th>
                    <th className="py-2 text-right">Reorder Pt</th>
                    <th className="py-2 text-right">Pending</th>
                    <th className="py-2">Risk</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {alerts.slice(0, 12).map((a) => (
                    <tr key={`${a.store_id}-${a.product_id}`}>
                      <td className="py-2.5 font-medium text-slate-800">{a.store_name}</td>
                      <td className="py-2.5 text-slate-700">{a.product_name}</td>
                      <td className="py-2.5 font-mono text-xs text-slate-500">{a.sku}</td>
                      <td className="py-2.5 text-right font-semibold">{a.current_stock}</td>
                      <td className="py-2.5 text-right text-slate-500">{a.reorder_point}</td>
                      <td className="py-2.5 text-right text-slate-500">{a.pending_orders}</td>
                      <td className="py-2.5">
                        <span
                          className={`px-2 py-0.5 rounded-full text-xs font-semibold ${
                            a.risk_level === "critical"
                              ? "bg-red-100 text-red-800"
                              : a.risk_level === "high"
                              ? "bg-amber-100 text-amber-800"
                              : "bg-yellow-100 text-yellow-800"
                          }`}
                        >
                          {a.risk_level}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <ResearchDisclaimer />
        </>
      )}
    </AppShell>
  );
}

function KpiCard({
  icon,
  label,
  value,
  sub,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  sub: string;
}) {
  return (
    <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-2">
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium text-slate-500">{label}</span>
        {icon}
      </div>
      <div className="text-2xl font-bold text-slate-900">{value}</div>
      <div className="text-xs text-slate-500">{sub}</div>
    </div>
  );
}
