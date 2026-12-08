"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Boxes,
  ChevronDown,
  Compass,
  PackageCheck,
  ShoppingBag,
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
import { AppShell, useSimpleMode } from "@/components/layout/AppShell";
import { ResearchDisclaimer } from "@/components/synthetic-badge";
import { EmptyState, ErrorBanner } from "@/components/ui/FeedbackStates";
import { useI18n } from "@/lib/i18n";
import {
  getApiErrorMessage,
  getDashboard,
  getRetailerPickups,
  getStockoutAlerts,
  getStores,
  isForbiddenError,
} from "@/lib/api";

export default function DashboardPage() {
  const { t } = useI18n();
  const [simpleMode] = useSimpleMode();
  const [stores, setStores] = useState<any[]>([]);
  const [storeId, setStoreId] = useState<string>("");
  const [dash, setDash] = useState<any>(null);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [pendingPickups, setPendingPickups] = useState<number>(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [forbidden, setForbidden] = useState(false);

  const load = useCallback(async (sid?: string) => {
    setLoading(true);
    setError(null);
    setForbidden(false);
    try {
      const [d, a, st, pk] = await Promise.all([
        getDashboard(sid || undefined),
        getStockoutAlerts(sid || undefined),
        getStores(),
        getRetailerPickups().catch(() => []),
      ]);
      setDash(d);
      setAlerts(a);
      setStores(st);
      const activePickups = (pk || []).filter(
        (p: any) => p.status === "submitted" || p.status === "accepted" || p.status === "packing"
      );
      setPendingPickups(activePickups.length);
    } catch (err) {
      setForbidden(isForbiddenError(err));
      setError(getApiErrorMessage(err, "Unable to load store overview."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const k = dash?.kpis;
  const btnSize = simpleMode ? "min-h-[54px] text-base px-5" : "min-h-[44px] text-sm px-4";

  return (
    <AppShell
      title={t("dashboard.title")}
      subtitle={t("dashboard.subtitle")}
    >
      <div className="flex flex-wrap items-center justify-between gap-3 bg-white p-4 rounded-xl border border-slate-200">
        <label htmlFor="dashboard-store-filter" className="text-sm font-semibold text-slate-700">
          Store Filter
        </label>
        <select
          id="dashboard-store-filter"
          value={storeId}
          onChange={(e) => {
            setStoreId(e.target.value);
            load(e.target.value);
          }}
          className="min-h-[44px] px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
        >
          <option value="">All My Stores</option>
          {stores.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name} ({s.region})
            </option>
          ))}
        </select>
      </div>

      {error && <ErrorBanner message={error} isForbidden={forbidden} onRetry={() => load(storeId)} />}

      {loading ? (
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-28 rounded-xl bg-slate-200 animate-pulse" />
          ))}
        </div>
      ) : !k ? null : (
        <>
          {/* Priority Operational Cards */}
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <KpiCard
              simple={simpleMode}
              icon={<PackageCheck className="w-5 h-5 text-blue-600" />}
              label={t("retailer.pendingPickups")}
              value={String(pendingPickups)}
              sub="Orders waiting to be packed or collected"
            />
            <KpiCard
              simple={simpleMode}
              icon={<AlertTriangle className="w-5 h-5 text-amber-600" />}
              label={t("retailer.lowStock")}
              value={String(k.low_stock_products + k.stockout_products)}
              sub={`${k.stockout_products} out of stock`}
            />
            <KpiCard
              simple={simpleMode}
              icon={<ShoppingBag className="w-5 h-5 text-emerald-600" />}
              label={t("retailer.todaySales")}
              value={`${k.daily_sales_units} units`}
              sub={`7-day total: ${k.weekly_sales_units} units`}
            />
            <KpiCard
              simple={simpleMode}
              icon={<Boxes className="w-5 h-5 text-indigo-600" />}
              label="7-Day Revenue"
              value={`₹${Number(k.weekly_revenue).toLocaleString()}`}
              sub={`${k.total_products} active items`}
            />
          </div>

          {/* Large Primary Action Buttons */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <Link
              href="/retailer/operations?tab=pickups"
              className={`${btnSize} rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-semibold flex items-center justify-center gap-2`}
            >
              <PackageCheck className="w-5 h-5" />
              {t("dashboard.reviewPickups")}
            </Link>
            <Link
              href="/inventory"
              className={`${btnSize} rounded-xl bg-slate-900 hover:bg-slate-800 text-white font-semibold flex items-center justify-center gap-2`}
            >
              <Boxes className="w-5 h-5" />
              {t("dashboard.updateStock")}
            </Link>
            <Link
              href="/replenishment"
              className={`${btnSize} rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-semibold flex items-center justify-center gap-2`}
            >
              <Compass className="w-5 h-5" />
              {t("dashboard.restockProducts")}
            </Link>
          </div>
          <div className="flex justify-end">
            <Link
              href="/dashboard/sales-analytics"
              className="text-xs font-semibold text-blue-600 hover:underline"
            >
              Open Sales &amp; Pickup Analytics →
            </Link>
          </div>

          {/* Important Low-Stock Alerts */}
          <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h2 className={`font-bold text-slate-900 ${simpleMode ? "text-lg" : "text-base"}`}>
                {t("dashboard.importantAlerts")}
              </h2>
              <Link href="/inventory" className="text-sm text-blue-600 font-medium hover:underline">
                Manage Inventory →
              </Link>
            </div>
            {alerts.length === 0 ? (
              <EmptyState
                title="All stocked up"
                description="No low-stock or out-of-stock alerts right now."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className={`w-full text-left ${simpleMode ? "text-base" : "text-sm"}`}>
                  <thead className="text-xs text-slate-500 border-b border-slate-200">
                    <tr>
                      <th className="py-2 pr-3">Store</th>
                      <th className="py-2 pr-3">Product</th>
                      <th className="py-2 pr-3 text-right">On Hand</th>
                      <th className="py-2 pr-3 text-right">Reorder At</th>
                      <th className="py-2">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {alerts.slice(0, simpleMode ? 6 : 12).map((a) => (
                      <tr key={`${a.store_id}-${a.product_id}`}>
                        <td className="py-2.5 pr-3 font-medium text-slate-800">{a.store_name}</td>
                        <td className="py-2.5 pr-3 text-slate-700">{a.product_name}</td>
                        <td className="py-2.5 pr-3 text-right font-semibold">{a.current_stock}</td>
                        <td className="py-2.5 pr-3 text-right text-slate-500">{a.reorder_point}</td>
                        <td className="py-2.5">
                          <span
                            className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                              a.risk_level === "critical"
                                ? "bg-red-100 text-red-800"
                                : a.risk_level === "high"
                                ? "bg-amber-100 text-amber-800"
                                : "bg-yellow-100 text-yellow-800"
                            }`}
                          >
                            {a.risk_level === "critical" ? "Out / Critical" : "Low Stock"}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* 30-day Sales Trend (hidden in Simple Mode to reduce clutter) */}
          {!simpleMode && (
            <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold text-slate-900">30-Day Sales Trend (Units Sold)</h2>
                <span className="text-xs text-slate-500">Observed store sales</span>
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
                      name="Sales"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {/* Optional Advanced Analytics Disclosure */}
          <details className="bg-white p-5 rounded-xl border border-slate-200">
            <summary className="cursor-pointer font-semibold text-slate-800 text-sm flex items-center justify-between list-none">
              <span className="flex items-center gap-2">
                <TrendingUp className="w-4 h-4 text-blue-600" />
                Advanced Analytics &amp; Demand Forecasting (Optional)
              </span>
              <ChevronDown className="w-4 h-4 text-slate-500" />
            </summary>
            <div className="pt-4 mt-4 border-t border-slate-100 space-y-4">
              <div className="grid sm:grid-cols-2 gap-3 text-sm">
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">7-Day Forecasted Demand (F2)</div>
                  <div className="text-lg font-bold text-slate-900">{k.forecasted_demand_7d} units</div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">Unmet Demand Signals (7d)</div>
                  <div className="text-lg font-bold text-slate-900">{k.unmet_demand_signals_7d}</div>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                <Link
                href="/dashboard/sales-analytics"
                className="min-h-[44px] inline-flex items-center px-3 py-2 rounded-lg bg-blue-600 text-white text-xs font-semibold hover:bg-blue-500"
              >
                Sales Analytics →
              </Link>
              <Link href="/forecasts" className="min-h-[44px] inline-flex items-center px-3 py-2 rounded-lg border border-slate-300 text-xs font-semibold hover:bg-slate-50">
                  Demand Forecasting
                </Link>
                <Link href="/signals" className="min-h-[44px] inline-flex items-center px-3 py-2 rounded-lg border border-slate-300 text-xs font-semibold hover:bg-slate-50">
                  Demand Signals
                </Link>
                <Link href="/research" className="min-h-[44px] inline-flex items-center px-3 py-2 rounded-lg border border-slate-300 text-xs font-semibold hover:bg-slate-50">
                  F2 vs F0+ Research
                </Link>
                <Link href="/dashboard/command-center" className="min-h-[44px] inline-flex items-center px-3 py-2 rounded-lg border border-slate-300 text-xs font-semibold hover:bg-slate-50">
                  Command Center
                </Link>
              </div>
              <ResearchDisclaimer />
            </div>
          </details>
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
  simple = false,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  sub: string;
  simple?: boolean;
}) {
  return (
    <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-2">
      <div className="flex items-center justify-between">
        <span className={`font-medium text-slate-600 ${simple ? "text-sm" : "text-xs"}`}>{label}</span>
        {icon}
      </div>
      <div className={`font-bold text-slate-900 ${simple ? "text-3xl" : "text-2xl"}`}>{value}</div>
      <div className={`text-slate-500 ${simple ? "text-sm" : "text-xs"}`}>{sub}</div>
    </div>
  );
}
