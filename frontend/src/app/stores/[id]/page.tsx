"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowRight, CheckCircle2, Clock, MapPin, Sparkles } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { ProductCard, type ProductStock } from "@/components/ui/product-card";
import { ErrorBanner } from "@/components/ui/FeedbackStates";
import { createShoppingList, getApiErrorMessage, getPublicStoreProfile } from "@/lib/api";

function mapStockStatus(status?: string): ProductStock {
  if (status === "out_of_stock") return "out-of-stock";
  if (status === "low_stock") return "low-stock";
  return "in-stock";
}

export default function StoreProfilePage() {
  const params = useParams();
  const storeId = String(params?.id || "");
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    if (storeId) {
      setError(null);
      getPublicStoreProfile(storeId)
        .then(setData)
        .catch((err) => setError(getApiErrorMessage(err, "Unable to load store profile.")));
    }
  }, [storeId]);

  if (error) {
    return (
      <AppShell title="Store Profile" subtitle="Store lookup failed">
        <ErrorBanner message={error} />
      </AppShell>
    );
  }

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
      {toast && (
        <div className="p-3 rounded-xl bg-blue-50 border border-blue-200 text-xs text-blue-900 font-medium">
          {toast}
        </div>
      )}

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

      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-bold text-slate-900">Store Catalog &amp; Reported Availability</h3>
          <span className="text-xs text-slate-500">{data.catalog?.length || 0} products [SYNTHETIC]</span>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {(data.catalog || []).map((c: any) => (
            <ProductCard
              key={c.product_id}
              title={c.name}
              merchant={s.name}
              badge={c.category}
              href={`/products/${c.product_id}`}
              price={Number(c.listed_price)}
              currency="INR"
              locale="en-IN"
              stock={mapStockStatus(c.stock_status)}
              stockCount={Number(c.current_stock ?? 0)}
              shipping={
                c.is_stale
                  ? "Inventory >48h old [SYNTHETIC]"
                  : "Local pickup available [SYNTHETIC]"
              }
              onAddToCart={async () => {
                await createShoppingList({
                  store_id: storeId,
                  title: `${s.name} List`,
                  allow_substitutions: true,
                  items: [{ product_id: c.product_id, quantity: 1 }],
                });
                setToast(`Added ${c.name} to a shopping list for ${s.name}.`);
              }}
              footerSlot={
                <Link
                  href={`/products/${c.product_id}`}
                  className="inline-flex w-full min-h-[36px] items-center justify-center gap-1.5 rounded-lg border border-slate-200 hover:bg-slate-50 text-slate-700 text-xs font-semibold px-3 py-1.5 transition"
                >
                  Check Availability <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              }
            />
          ))}
        </div>
      </div>
    </AppShell>
  );
}
