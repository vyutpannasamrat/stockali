"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { CheckCircle2, Clock, MapPin, Sparkles } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { getPublicStoreProfile } from "@/lib/api";

export default function StoreProfilePage() {
  const params = useParams();
  const storeId = String(params?.id || "");
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    if (storeId) {
      getPublicStoreProfile(storeId).then(setData);
    }
  }, [storeId]);

  if (!data) {
    return (
      <AppShell title="Store Profile" subtitle="Loading store catalog & verification details...">
        <div className="bg-white p-6 rounded-xl border border-slate-200 text-sm text-slate-500">Loading...</div>
      </AppShell>
    );
  }

  const s = data.store;
  return (
    <AppShell title={s.name} subtitle={`${s.business_category} · ${s.region}`}>
      <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-2 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-slate-700 font-semibold">
            <MapPin className="w-4 h-4 text-blue-600" /> {s.address}
          </div>
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-100 text-emerald-800 font-semibold">
            <CheckCircle2 className="w-3.5 h-3.5" /> {s.verification_status.toUpperCase()}
          </span>
        </div>
        <div className="text-slate-600 flex items-center gap-4">
          <span className="inline-flex items-center gap-1">
            <Clock className="w-3.5 h-3.5" /> {s.opening_hours}
          </span>
          <span>Phone: {s.contact_phone}</span>
        </div>
        <div className="text-slate-500">{s.verification_explanation} · {s.pickup_policies}</div>
      </div>

      {data.highlights?.length > 0 && (
        <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-2">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-amber-500" /> Store Highlights
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
            {data.highlights.map((h: any) => (
              <div key={h.id} className="p-3 rounded-lg bg-amber-50/60 border border-amber-200">
                <div className="font-bold text-slate-900">{h.product_name}</div>
                <div className="text-slate-600 mt-0.5">{h.reason}</div>
                <div className="text-[11px] text-amber-800 mt-1 font-semibold">
                  {h.is_sponsored ? "Sponsored" : "Data-Driven Highlight"} · {h.highlight_type}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="bg-white p-5 rounded-xl border border-slate-200">
        <h3 className="text-sm font-bold text-slate-900 mb-3">Store Catalog & Reported Availability</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="text-slate-500 border-b border-slate-200">
              <tr>
                <th className="py-2 pr-4">Product</th>
                <th className="py-2 pr-4">Category</th>
                <th className="py-2 pr-4">Price</th>
                <th className="py-2 pr-4">Reported Stock</th>
                <th className="py-2 pr-4">Freshness</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.catalog.map((c: any) => (
                <tr key={c.product_id}>
                  <td className="py-2 pr-4 font-semibold text-slate-900">{c.name}</td>
                  <td className="py-2 pr-4 text-slate-600">{c.category}</td>
                  <td className="py-2 pr-4">₹{c.listed_price}</td>
                  <td className="py-2 pr-4 font-semibold">{c.stock_status} ({c.current_stock})</td>
                  <td className="py-2 pr-4 text-slate-500">{c.is_stale ? "Stale (>48h)" : "Fresh"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </AppShell>
  );
}
