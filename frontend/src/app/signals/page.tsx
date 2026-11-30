"use client";

import React, { useEffect, useState } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/layout/AppShell";
import { ResearchDisclaimer } from "@/components/synthetic-badge";
import { EmptyState, ErrorBanner } from "@/components/ui/FeedbackStates";
import { INTEL_CHART, INTEL_SURFACE } from "@/lib/theme";
import { getApiErrorMessage, getRestockRequests, getSignalsSummary, isForbiddenError } from "@/lib/api";

export default function SignalsPage() {
  const [summary, setSummary] = useState<any>(null);
  const [requests, setRequests] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [forbidden, setForbidden] = useState(false);

  async function load() {
    setLoading(true);
    setError(null);
    setForbidden(false);
    try {
      const s = await getSignalsSummary({ days: 30 });
      setSummary(s);
      const r = await getRestockRequests().catch(() => []);
      setRequests(r);
    } catch (err) {
      setForbidden(isForbiddenError(err));
      setError(getApiErrorMessage(err, "Sign in as Retailer or Admin to view demand signals."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  return (
    <AppShell
      title="Customer Demand Signals"
      subtitle="Deduplicated, bot-filtered customer activity (F1, F2, F3) — estimated signals, not observed sales"
    >
      {error && <ErrorBanner dark message={error} isForbidden={forbidden} onRetry={load} />}
      {loading ? (
        <div className="h-64 bg-slate-900 border border-slate-800 rounded-xl animate-pulse" />
      ) : !summary ? (
        !error && (
          <EmptyState
            dark
            title="No demand signals available"
            description="Customer demand signal summaries will appear once events are recorded."
          />
        )
      ) : (
        <>
          <div className="grid sm:grid-cols-5 gap-4">
            {[
              { label: "Views (F1)", val: summary.totals.view },
              { label: "Searches (F1)", val: summary.totals.search },
              { label: "OOS Searches (F2)", val: summary.totals.oos_search },
              { label: "Notify-Me (F2)", val: summary.totals.notify_me },
              { label: "Unavail. Pickup (F3)", val: summary.totals.unavailable_pickup },
            ].map((c) => (
              <div key={c.label} className={`${INTEL_SURFACE.card} p-4`}>
                <div className="text-xs text-slate-400">{c.label}</div>
                <div className="text-2xl font-bold text-cyan-400 mt-1">{c.val}</div>
              </div>
            ))}
          </div>

          <div className={`${INTEL_SURFACE.card} p-5 space-y-3`}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-semibold text-white">
                30-Day Unmet Demand Signal Trends (OOS Searches, Notify-Me, Unavailable Pickup)
              </h2>
              <span className="text-xs text-slate-400">
                Bot-filtered events excluded: {summary.bot_filtered_events}
              </span>
            </div>
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={summary.daily_series}>
                  <CartesianGrid strokeDasharray="3 3" stroke={INTEL_CHART.grid} />
                  <XAxis dataKey="date" tick={{ fontSize: 11, fill: INTEL_CHART.axis }} stroke={INTEL_CHART.grid} />
                  <YAxis tick={{ fontSize: 11, fill: INTEL_CHART.axis }} stroke={INTEL_CHART.grid} />
                  <Tooltip contentStyle={INTEL_CHART.tooltipStyle} />
                  <Legend wrapperStyle={{ color: "#cbd5e1", fontSize: "12px" }} />
                  <Line type="monotone" dataKey="oos_search" stroke="#f87171" name="OOS Searches (F2)" dot={false} />
                  <Line type="monotone" dataKey="notify_me" stroke="#38bdf8" name="Notify-Me (F2)" dot={false} />
                  <Line type="monotone" dataKey="unavailable_pickup" stroke="#fbbf24" name="Unavail. Pickup (F3)" dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="grid lg:grid-cols-2 gap-6">
            <div className={`${INTEL_SURFACE.card} p-5 space-y-3`}>
              <h2 className="font-semibold text-white">Top Products by Unmet Demand Signals</h2>
              <table className="w-full text-sm text-left">
                <thead className="text-xs text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="py-2">Product</th>
                    <th className="py-2">Category</th>
                    <th className="py-2 text-right">Signals</th>
                  </tr>
                </thead>
                <tbody className={INTEL_SURFACE.tableRow}>
                  {summary.top_unmet_demand_products.map((p: any) => (
                    <tr key={p.product_id}>
                      <td className="py-2 font-medium text-slate-100">{p.name}</td>
                      <td className="py-2 text-slate-400">{p.category}</td>
                      <td className="py-2 text-right font-semibold text-rose-400">
                        {p.unmet_signal_count}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className={`${INTEL_SURFACE.card} p-5 space-y-3`}>
              <h2 className="font-semibold text-white">
                Open Customer Restock Requests
              </h2>
              {requests.length === 0 ? (
                <div className="text-xs text-slate-400 py-4">
                  Sign in as Retailer or Admin to view store-specific open restock requests.
                </div>
              ) : (
                <div className="divide-y divide-slate-800 max-h-64 overflow-y-auto">
                  {requests.slice(0, 10).map((r) => (
                    <div key={r.id} className="py-2 flex justify-between text-xs">
                      <div>
                        <div className="font-medium text-slate-100">{r.product_name}</div>
                        <div className="text-slate-400">{r.store_name}</div>
                      </div>
                      <span className="px-2 py-0.5 h-fit rounded bg-cyan-500/15 text-cyan-300 border border-cyan-500/30 font-medium">
                        {r.status}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          <ResearchDisclaimer dark />
        </>
      )}
    </AppShell>
  );
}
