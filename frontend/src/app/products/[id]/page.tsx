"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { Bell, CheckCircle2, ClipboardList, MapPin, PackageX, Store } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import DepotOrderButton from "@/components/ui/depot-order-button";
import { EmptyState, ErrorBanner } from "@/components/ui/FeedbackStates";
import { useI18n } from "@/lib/i18n";
import {
  createRestockRequest,
  createShoppingList,
  getApiErrorMessage,
  getProductDetail,
  recordCustomerEvent,
  reportListing,
} from "@/lib/api";

const CITY_PRESETS = [
  { label: "Bengaluru", lat: 12.9716, lon: 77.5946 },
  { label: "Hyderabad", lat: 17.385, lon: 78.4867 },
  { label: "Chennai", lat: 13.0827, lon: 80.2707 },
  { label: "Mumbai", lat: 19.076, lon: 72.8777 },
  { label: "New Delhi", lat: 28.6139, lon: 77.209 },
  { label: "Pune", lat: 18.5204, lon: 73.8567 },
];

export default function ProductDetailPage() {
  const { t } = useI18n();
  const params = useParams();
  const productId = params?.id as string;
  const [data, setData] = useState<any>(null);
  const [lat, setLat] = useState(12.9716);
  const [lon, setLon] = useState(77.5946);
  const [radiusKm, setRadiusKm] = useState(15);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [reportReason, setReportReason] = useState("Price mismatch");
  const [reportDetails, setReportDetails] = useState("");
  const [reportOpen, setReportOpen] = useState(false);

  const load = useCallback(async () => {
    if (!productId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await getProductDetail(productId, { lat, lon });
      setData(res);
      recordCustomerEvent({
        product_id: productId,
        session_id: "web_customer_session",
        event_type: "view",
      }).catch(() => {});
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to load product availability."));
    } finally {
      setLoading(false);
    }
  }, [productId, lat, lon]);

  useEffect(() => {
    load();
  }, [load]);

  async function handleNotifyMe(storeId: string, storeName: string) {
    try {
      await createRestockRequest({ store_id: storeId, product_id: productId });
      setToast(`We'll notify you when ${data?.product?.name || "this item"} is back in stock at ${storeName}.`);
    } catch (err) {
      setToast(getApiErrorMessage(err, "Please sign in to request stock notifications."));
    }
  }

  async function handleUnavailablePickup(storeId: string, storeName: string) {
    try {
      await recordCustomerEvent({
        store_id: storeId,
        product_id: productId,
        session_id: `pickup_${Date.now()}`,
        event_type: "unavailable_pickup",
      });
      setToast(`Thanks! We've let ${storeName} know you wanted to pick up this item.`);
    } catch {
      setToast("Could not record feedback right now.");
    }
  }

  async function handleAddToList(storeId: string, storeName: string) {
    try {
      await createShoppingList({
        store_id: storeId,
        title: `${storeName} List`,
        allow_substitutions: true,
        items: [{ product_id: productId, quantity: 1 }],
      });
      setToast(`Added ${data?.product?.name || "item"} to a new shopping list for ${storeName}.`);
    } catch (err) {
      const msg = getApiErrorMessage(err, "Sign in as a customer to add items to your shopping list.");
      setToast(msg);
      throw new Error(msg);
    }
  }

  const filteredAvailability = (data?.availability || []).filter(
    (st: any) => st.distance_km === null || st.distance_km === undefined || st.distance_km <= radiusKm
  );

  return (
    <AppShell
      title={data?.product?.name || "Product Availability"}
      subtitle={data?.product ? `${data.product.category}` : "Check availability and compare nearby stores"}
    >
      {toast && (
        <div
          role="status"
          className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-sm text-emerald-900 flex flex-wrap items-center justify-between gap-2"
        >
          <span className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-700" />
            <span>{toast}</span>
          </span>
          <Link href="/shopping-lists" className="text-xs font-semibold underline text-emerald-900">
            View Shopping Lists
          </Link>
        </div>
      )}

      {error && <ErrorBanner message={error} onRetry={load} />}

      {loading ? (
        <div className="h-48 rounded-xl bg-slate-200 animate-pulse" />
      ) : !data ? null : (
        <div className="space-y-6">
          {/* Product Header */}
          <div className="bg-white p-5 sm:p-6 rounded-xl border border-slate-200 flex flex-wrap justify-between gap-4">
            <div className="space-y-1.5 max-w-xl">
              <div className="text-xs font-semibold text-blue-700 uppercase tracking-wide">
                {data.product.category}
              </div>
              <h2 className="text-2xl font-bold text-slate-900">{data.product.name}</h2>
              <p className="text-sm text-slate-600">{data.product.description}</p>
            </div>
            <div className="text-left sm:text-right">
              <div className="text-xs text-slate-500">Typical Price</div>
              <div className="text-2xl font-bold text-slate-900">
                ₹{Number(data.product.unit_price).toFixed(2)}
              </div>
            </div>
          </div>

          {/* Location & Radius Controls */}
          <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h3 className="font-semibold text-slate-900 flex items-center gap-2">
                <MapPin className="w-4 h-4 text-blue-600" /> {t("customer.compareStores")}
              </h3>
              <div className="flex flex-wrap items-center gap-2">
                {CITY_PRESETS.map((c) => (
                  <button
                    key={c.label}
                    type="button"
                    onClick={() => {
                      setLat(c.lat);
                      setLon(c.lon);
                    }}
                    className={`min-h-[36px] px-3 py-1.5 rounded-lg text-xs font-medium border ${
                      Math.abs(lat - c.lat) < 0.01 && Math.abs(lon - c.lon) < 0.01
                        ? "bg-blue-600 border-blue-600 text-white"
                        : "bg-slate-50 border-slate-200 text-slate-700 hover:bg-slate-100"
                    }`}
                  >
                    {c.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-4 pt-1">
              <label htmlFor="product-radius" className="text-sm font-medium text-slate-700">
                Search distance: <span className="font-bold text-blue-700">{radiusKm} km</span>
              </label>
              <input
                id="product-radius"
                type="range"
                min={2}
                max={25}
                value={radiusKm}
                onChange={(e) => setRadiusKm(Number(e.target.value))}
                className="flex-1 min-w-[160px] max-w-xs accent-blue-600"
              />
            </div>

            {/* Store Comparison List */}
            {filteredAvailability.length === 0 ? (
              <EmptyState
                title="No stores found within this distance"
                description={`Try increasing your search distance beyond ${radiusKm} km or selecting another city.`}
              />
            ) : (
              <div className="divide-y divide-slate-100">
                {filteredAvailability.map((st: any) => (
                  <div
                    key={st.store_id}
                    className="py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Link
                          href={`/stores/${st.store_id}`}
                          className="font-semibold text-slate-900 hover:text-blue-600 flex items-center gap-1.5"
                        >
                          <Store className="w-4 h-4 text-slate-400" />
                          {st.store_name}
                        </Link>
                        {st.distance_km !== null && st.distance_km !== undefined && (
                          <span className="text-xs px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 font-medium">
                            {st.distance_km} km away
                          </span>
                        )}
                      </div>
                      <div className="text-xs text-slate-600">
                        {st.address} · {st.region}
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2.5">
                      {st.stock_status === "out_of_stock" ? (
                        <>
                          <span className="px-3 py-1 rounded-full bg-red-100 text-red-800 text-xs font-semibold">
                            Out of Stock
                          </span>
                          <button
                            type="button"
                            onClick={() => handleNotifyMe(st.store_id, st.store_name)}
                            className="min-h-[44px] inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold"
                          >
                            <Bell className="w-4 h-4" /> Notify Me
                          </button>
                          <button
                            type="button"
                            onClick={() => handleUnavailablePickup(st.store_id, st.store_name)}
                            className="min-h-[44px] inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 hover:bg-slate-50 text-xs font-medium text-slate-700"
                          >
                            <PackageX className="w-4 h-4" /> Request Item
                          </button>
                        </>
                      ) : (
                        <>
                          <span
                            className={`px-3 py-1 rounded-full text-xs font-semibold ${
                              st.stock_status === "low_stock"
                                ? "bg-amber-100 text-amber-800"
                                : "bg-emerald-100 text-emerald-800"
                            }`}
                          >
                            {st.stock_status === "low_stock"
                              ? `Low Stock (${st.current_stock} left)`
                              : `In Stock (${st.current_stock})`}
                          </span>
                          <DepotOrderButton
                            label="Add to List"
                            doneLabel="Added to List"
                            doneMessage={`Added ${data?.product?.name || "item"} to pickup list at ${st.store_name}.`}
                            className="!max-w-[200px]"
                            onOrder={() => handleAddToList(st.store_id, st.store_name)}
                          />
                        </>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-4 space-y-3">
            <div className="flex items-center justify-between">
              <div className="text-xs text-slate-600">
                Spot an incorrect price, unavailable stock, or misleading store listing?
              </div>
              <button
                type="button"
                onClick={() => setReportOpen((prev) => !prev)}
                className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                {reportOpen ? "Close Report" : "Report Listing"}
              </button>
            </div>
            {reportOpen && (
              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  try {
                    await reportListing({
                      product_id: productId,
                      reason: reportReason,
                      details: reportDetails.trim() || "Customer flagged listing accuracy.",
                    });
                    setToast("Listing report submitted to STOCKALI Admin governance queue.");
                    setReportDetails("");
                    setReportOpen(false);
                  } catch (err: any) {
                    setToast(getApiErrorMessage(err, "Sign in to submit a listing report."));
                  }
                }}
                className="flex flex-wrap gap-2 items-center pt-1"
              >
                <select
                  aria-label="Report reason"
                  value={reportReason}
                  onChange={(e) => setReportReason(e.target.value)}
                  className="px-2.5 py-1.5 rounded border border-slate-300 text-xs"
                >
                  <option value="Price mismatch">Price mismatch</option>
                  <option value="Stock discrepancy">Stock discrepancy</option>
                  <option value="Incorrect product info">Incorrect product info</option>
                </select>
                <input
                  required
                  value={reportDetails}
                  onChange={(e) => setReportDetails(e.target.value)}
                  placeholder="Describe the issue..."
                  aria-label="Report details"
                  className="flex-1 min-w-[200px] px-2.5 py-1.5 rounded border border-slate-300 text-xs"
                />
                <button
                  type="submit"
                  className="px-3 py-1.5 rounded bg-slate-900 text-white text-xs font-semibold"
                >
                  Submit Report
                </button>
              </form>
            )}
          </div>
        </div>
      )}
    </AppShell>
  );
}
