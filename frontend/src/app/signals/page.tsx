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
import { getRestockRequests, getSignalsSummary } from "@/lib/api";

export default function SignalsPage() {
  const [summary, setSummary] = useState<any>(null);
  const [requests, setRequests] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function load() {
      setLoading(true);
      try {
        const s = await getSignalsSummary({ days: 30 });
        setSummary(s);
        const r = await getRestockRequests().catch(() => []);
        setRequests(r);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  return (
    <AppShell
      title="Customer Demand Signals"
      subtitle="Deduplicated, bot-filtered customer activity (F1, F2, F3) — estimated signals, not observed sales"
    >
      {loading || !summary ? (
        <div className="h-64 bg-slate-200 rounded-xl animate-pulse" />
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
              <div key={c.label} className="bg-white p-4 rounded-xl border border-slate-200">
                <div className="text-xs text-slate-500">{c.label}</div>
                <div className="text-2xl font-bold text-slate-900 mt-1">{c.val}</div>
              </div>
            ))}
          </div>

          <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-slate-900">
                30-Day Unmet Demand Signal Trends (OOS Searches, Notify-Me, Unavailable Pickup)
              </h2>
              <span className="text-xs text-slate-500">
                Bot-filtered events excluded: {summary.bot_filtered_events}
              </span>
            </div>
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={summary.daily_series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="oos_search" stroke="#dc2626" name="OOS Searches (F2)" dot={false} />
                  <Line type="monotone" dataKey="notify_me" stroke="#2563eb" name="Notify-Me (F2)" dot={false} />
                  <Line type="monotone" dataKey="unavailable_pickup" stroke="#d97706" name="Unavail. Pickup (F3)" dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="grid lg:grid-cols-2 gap-6">
            <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
              <h2 className="font-semibold text-slate-900">Top Products by Unmet Demand Signals</h2>
              <table className="w-full text-sm text-left">
                <thead className="text-xs text-slate-500 border-b">
                  <tr>
                    <th className="py-2">Product</th>
                    <th className="py-2">Category</th>
                    <th className="py-2 text-right">Signals</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {summary.top_unmet_demand_products.map((p: any) => (
                    <tr key={p.product_id}>
                      <td className="py-2 font-medium text-slate-800">{p.name}</td>
                      <td className="py-2 text-slate-500">{p.category}</td>
                      <td className="py-2 text-right font-semibold text-rose-600">
                        {p.unmet_signal_count}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
              <h2 className="font-semibold text-slate-900">
                Open Customer Restock Requests
              </h2>
              {requests.length === 0 ? (
                <div className="text-xs text-slate-500 py-4">
                  Sign in as Retailer or Admin to view store-specific open restock requests.
                </div>
              ) : (
                <div className="divide-y divide-slate-100 max-h-64 overflow-y-auto">
                  {requests.slice(0, 10).map((r) => (
                    <div key={r.id} className="py-2 flex justify-between text-xs">
                      <div>
                        <div className="font-medium text-slate-800">{r.product_name}</div>
                        <div className="text-slate-500">{r.store_name}</div>
                      </div>
                      <span className="px-2 py-0.5 h-fit rounded bg-blue-50 text-blue-700 font-medium">
                        {r.status}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          <ResearchDisclaimer />
        </>
      )}
    </AppShell>
  );
}
