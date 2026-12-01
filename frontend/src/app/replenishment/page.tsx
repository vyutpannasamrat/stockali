"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { ResearchDisclaimer } from "@/components/synthetic-badge";
import { getReplenishment, getRetailerStores } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export default function ReplenishmentPage() {
  const { t } = useI18n();
  const [stores, setStores] = useState<any[]>([]);
  const [storeId, setStoreId] = useState("");
  const [onlyReorder, setOnlyReorder] = useState(true);
  const [recs, setRecs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  async function load(sid?: string, only?: boolean) {
    setLoading(true);
    try {
      const [data, st] = await Promise.all([
        getReplenishment({ store_id: sid || undefined, only_reorder: only }),
        stores.length ? Promise.resolve(stores) : getRetailerStores(),
      ]);
      setRecs(data);
      if (!stores.length) setStores(st);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load("", true);
  }, []);

  return (
    <AppShell
      title={t("replenishment.title")}
      subtitle={t("replenishment.subtitle")}
    >
      <div className="bg-white p-4 rounded-xl border border-slate-200 flex flex-wrap gap-4 items-center justify-between">
        <select
          value={storeId}
          onChange={(e) => {
            setStoreId(e.target.value);
            load(e.target.value, onlyReorder);
          }}
          className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
        >
          <option value="">All Stores</option>
          {stores.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </select>

        <label className="inline-flex items-center gap-2 text-sm text-slate-700 cursor-pointer">
          <input
            type="checkbox"
            checked={onlyReorder}
            onChange={(e) => {
              setOnlyReorder(e.target.checked);
              load(storeId, e.target.checked);
            }}
            className="rounded"
          />
          Show only items needing reorder (Q &gt; 0)
        </label>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading recommendations...</div>
        ) : recs.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            No replenishment orders recommended for the current filter.
          </div>
        ) : (
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-xs text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Store / Product</th>
                <th className="px-4 py-3 text-right">Stock</th>
                <th className="px-4 py-3 text-right">Pending</th>
                <th className="px-4 py-3 text-right">Lead Time</th>
                <th className="px-4 py-3 text-right">Days Left</th>
                <th className="px-4 py-3 text-right">Suggested Q</th>
                <th className="px-4 py-3">Risk</th>
                <th className="px-4 py-3">Explanation</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {recs.map((r) => (
                <tr key={r.id}>
                  <td className="px-4 py-3">
                    <div className="font-medium text-slate-900">{r.product_name}</div>
                    <div className="text-xs text-slate-500">{r.store_name}</div>
                  </td>
                  <td className="px-4 py-3 text-right font-semibold">{r.current_stock}</td>
                  <td className="px-4 py-3 text-right text-slate-500">{r.pending_orders}</td>
                  <td className="px-4 py-3 text-right text-slate-500">{r.lead_time_days}d</td>
                  <td className="px-4 py-3 text-right">{r.days_of_stock_remaining ?? "—"}d</td>
                  <td className="px-4 py-3 text-right font-bold text-blue-700">
                    {r.suggested_reorder_qty}
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`px-2 py-0.5 rounded-full text-xs font-semibold ${
                        r.risk_level === "critical"
                          ? "bg-red-100 text-red-800"
                          : r.risk_level === "high"
                          ? "bg-amber-100 text-amber-800"
                          : r.risk_level === "medium"
                          ? "bg-yellow-100 text-yellow-800"
                          : "bg-emerald-100 text-emerald-800"
                      }`}
                    >
                      {r.risk_level}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600 max-w-xs">{r.explanation}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <ResearchDisclaimer />
    </AppShell>
  );
}
