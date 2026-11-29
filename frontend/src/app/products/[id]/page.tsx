"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { Bell, MapPin, PackageX, CheckCircle2 } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { createRestockRequest, getProductDetail, recordCustomerEvent } from "@/lib/api";

export default function ProductDetailPage() {
  const params = useParams();
  const productId = params?.id as string;
  const [data, setData] = useState<any>(null);
  const [lat, setLat] = useState(12.9716);
  const [lon, setLon] = useState(77.5946);
  const [loading, setLoading] = useState(true);
  const [toast, setToast] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    try {
      const res = await getProductDetail(productId, { lat, lon });
      setData(res);
      recordCustomerEvent({
        product_id: productId,
        session_id: "web_customer_session",
        event_type: "view",
      }).catch(() => {});
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (productId) load();
  }, [productId]);

  async function handleNotifyMe(storeId: string, storeName: string) {
    await createRestockRequest({ store_id: storeId, product_id: productId });
    setToast(`Restock notification requested for ${storeName} (logged as notify_me signal).`);
  }

  async function handleUnavailablePickup(storeId: string, storeName: string) {
    await recordCustomerEvent({
      store_id: storeId,
      product_id: productId,
      session_id: `pickup_${Date.now()}`,
      event_type: "unavailable_pickup",
    });
    setToast(`Recorded unavailable pickup event at ${storeName} (F3 signal).`);
  }

  async function handleOosSearch(storeId: string, storeName: string) {
    await recordCustomerEvent({
      store_id: storeId,
      product_id: productId,
      session_id: `oos_${Date.now()}`,
      event_type: "oos_search",
    });
    setToast(`Recorded out-of-stock search at ${storeName} (F2 signal).`);
  }

  return (
    <AppShell
      title={data?.product?.name || "Product Availability"}
      subtitle={data?.product ? `SKU: ${data.product.sku} · ${data.product.category}` : ""}
    >
      {toast && (
        <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{toast}</span>
        </div>
      )}

      {loading || !data ? (
        <div className="h-48 rounded-xl bg-slate-200 animate-pulse" />
      ) : (
        <div className="space-y-6">
          <div className="bg-white p-6 rounded-xl border border-slate-200 flex flex-wrap justify-between gap-4">
            <div className="space-y-1 max-w-xl">
              <div className="text-xs font-semibold text-blue-600 uppercase">
                {data.product.category} · {data.product.demand_pattern} demand
              </div>
              <h2 className="text-2xl font-bold text-slate-900">{data.product.name}</h2>
              <p className="text-sm text-slate-600">{data.product.description}</p>
            </div>
            <div className="text-right">
              <div className="text-xs text-slate-500">Unit Price</div>
              <div className="text-2xl font-bold text-slate-900">
                ₹{Number(data.product.unit_price).toFixed(2)}
              </div>
            </div>
          </div>

          <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h3 className="font-semibold text-slate-900 flex items-center gap-2">
                <MapPin className="w-4 h-4 text-blue-600" /> Nearby Store Availability (PostGIS)
              </h3>
              <div className="flex items-center gap-2 text-xs">
                <span>Ref Lat/Lon:</span>
                <input
                  type="number"
                  step="0.01"
                  value={lat}
                  onChange={(e) => setLat(Number(e.target.value))}
                  className="w-24 px-2 py-1 border rounded"
                />
                <input
                  type="number"
                  step="0.01"
                  value={lon}
                  onChange={(e) => setLon(Number(e.target.value))}
                  className="w-24 px-2 py-1 border rounded"
                />
                <button
                  onClick={load}
                  className="px-3 py-1 rounded bg-slate-900 text-white font-medium"
                >
                  Update
                </button>
              </div>
            </div>

            <div className="divide-y divide-slate-100">
              {data.availability.map((st: any) => (
                <div
                  key={st.store_id}
                  className="py-3.5 flex flex-wrap items-center justify-between gap-4"
                >
                  <div>
                    <div className="font-medium text-slate-900">{st.store_name}</div>
                    <div className="text-xs text-slate-500">
                      {st.address} · {st.region}
                      {st.distance_km !== null && ` · ${st.distance_km} km away`}
                    </div>
                  </div>

                  <div className="flex items-center gap-3">
                    {st.stock_status === "out_of_stock" ? (
                      <>
                        <span className="px-2.5 py-1 rounded-full bg-red-100 text-red-800 text-xs font-semibold">
                          Out of Stock (0)
                        </span>
                        <button
                          onClick={() => handleNotifyMe(st.store_id, st.store_name)}
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium"
                        >
                          <Bell className="w-3.5 h-3.5" /> Notify Me
                        </button>
                        <button
                          onClick={() => handleUnavailablePickup(st.store_id, st.store_name)}
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 hover:bg-slate-50 text-xs font-medium"
                        >
                          <PackageX className="w-3.5 h-3.5" /> Unavailable Pickup
                        </button>
                        <button
                          onClick={() => handleOosSearch(st.store_id, st.store_name)}
                          className="px-2.5 py-1.5 rounded-lg border border-amber-300 bg-amber-50 text-amber-800 text-xs"
                        >
                          Log OOS Search
                        </button>
                      </>
                    ) : st.stock_status === "low_stock" ? (
                      <span className="px-2.5 py-1 rounded-full bg-amber-100 text-amber-800 text-xs font-semibold">
                        Low Stock ({st.current_stock} left)
                      </span>
                    ) : (
                      <span className="px-2.5 py-1 rounded-full bg-emerald-100 text-emerald-800 text-xs font-semibold">
                        In Stock ({st.current_stock})
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
