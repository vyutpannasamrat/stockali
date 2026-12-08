"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { AppShell, useSimpleMode } from "@/components/layout/AppShell";
import DepotOrderButton from "@/components/ui/depot-order-button";
import { ErrorBanner } from "@/components/ui/FeedbackStates";
import { useI18n } from "@/lib/i18n";
import {
  createRetailerStore,
  decideDiscount,
  decideHighlight,
  getApiErrorMessage,
  getRestockCategories,
  getRetailerBatches,
  getRetailerDiscounts,
  getRetailerHighlights,
  getRetailerMovements,
  getRetailerPickups,
  getRetailerPrices,
  getRetailerRestockTrends,
  getRetailerStaff,
  getRetailerVerification,
  isForbiddenError,
  updateRetailerPickupStatus,
  uploadVerificationDocument,
} from "@/lib/api";

type TabKey = "pickups" | "batches" | "movements" | "pricing" | "categories" | "verification";

function OperationsTabSync({ onTab }: { onTab: (t: TabKey) => void }) {
  const searchParams = useSearchParams();
  useEffect(() => {
    const param = searchParams.get("tab") as TabKey | null;
    if (param && ["pickups", "batches", "movements", "pricing", "categories", "verification"].includes(param)) {
      onTab(param);
    }
  }, [searchParams, onTab]);
  return null;
}

export default function RetailerOperationsPage() {
  const { t } = useI18n();
  const [simpleMode] = useSimpleMode();
  const [tab, setTab] = useState<TabKey>("pickups");
  const [pickups, setPickups] = useState<any[]>([]);
  const [batches, setBatches] = useState<any[]>([]);
  const [movements, setMovements] = useState<any[]>([]);
  const [prices, setPrices] = useState<any[]>([]);
  const [discounts, setDiscounts] = useState<any[]>([]);
  const [categories, setCategories] = useState<any[]>([]);
  const [highlights, setHighlights] = useState<any[]>([]);
  const [verifications, setVerifications] = useState<any[]>([]);
  const [staff, setStaff] = useState<any[]>([]);
  const [restockTrends, setRestockTrends] = useState<any[]>([]);
  const [newStoreName, setNewStoreName] = useState("");
  const [newStoreRegion, setNewStoreRegion] = useState("North");
  const [newStoreAddress, setNewStoreAddress] = useState("");
  const [newStoreCategory, setNewStoreCategory] = useState("Groceries & Kirana");
  const [newStorePhone, setNewStorePhone] = useState("+91-98150-00000");
  const [newStoreHours, setNewStoreHours] = useState("08:00 - 22:00");
  const [docStoreId, setDocStoreId] = useState("");
  const [docType, setDocType] = useState("GST Certificate");
  const [docFile, setDocFile] = useState<File | null>(null);
  const [opMsg, setOpMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [forbidden, setForbidden] = useState(false);
  const [tabLoading, setTabLoading] = useState(false);
  const loadedTabsRef = React.useRef<Set<TabKey>>(new Set());
  const [tabReady, setTabReady] = useState(false);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const param = new URLSearchParams(window.location.search).get("tab") as TabKey | null;
      if (param && ["pickups", "batches", "movements", "pricing", "categories", "verification"].includes(param)) {
        setTab(param);
      }
    }
    setTabReady(true);
  }, []);

  async function loadTab(targetTab: TabKey, force = false) {
    if (!force && loadedTabsRef.current.has(targetTab)) return;
    setError(null);
    setForbidden(false);
    setTabLoading(true);
    try {
      if (targetTab === "pickups") {
        setPickups(await getRetailerPickups());
      } else if (targetTab === "batches") {
        setBatches(await getRetailerBatches());
      } else if (targetTab === "movements") {
        setMovements(await getRetailerMovements());
      } else if (targetTab === "pricing") {
        const [pr, dc] = await Promise.all([getRetailerPrices(), getRetailerDiscounts()]);
        setPrices(pr);
        setDiscounts(dc);
      } else if (targetTab === "categories") {
        const [rc, rt] = await Promise.all([getRestockCategories(), getRetailerRestockTrends()]);
        setCategories(rc);
        setRestockTrends(rt?.planned_vs_actual || []);
      } else if (targetTab === "verification") {
        const [hl, vr, st] = await Promise.all([
          getRetailerHighlights(),
          getRetailerVerification(),
          getRetailerStaff(),
        ]);
        setHighlights(hl);
        setVerifications(vr);
        setStaff(st);
      }
      loadedTabsRef.current.add(targetTab);
    } catch (err) {
      setForbidden(isForbiddenError(err));
      setError(getApiErrorMessage(err, "Retailer or Admin role required. Sign in as retailer1 on /login."));
    } finally {
      setTabLoading(false);
    }
  }

  async function loadAll() {
    await loadTab(tab, true);
  }

  useEffect(() => {
    if (tabReady) {
      loadTab(tab);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab, tabReady]);

  return (
    <AppShell
      title={t("operations.title")}
      subtitle="Manage pickup orders, stock batches, pricing, restock schedules, and store settings"
    >
      <Suspense fallback={null}>
        <OperationsTabSync onTab={setTab} />
      </Suspense>
      {error && <ErrorBanner message={error} isForbidden={forbidden} onRetry={loadAll} />}
      {tabLoading && (
        <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-200" aria-busy="true" aria-label="Loading tab">
          <div className="h-full w-1/3 bg-blue-600 animate-pulse rounded-full" />
        </div>
      )}

      <div className="flex flex-wrap gap-2 bg-white p-3 rounded-xl border border-slate-200">
        {(
          [
            { id: "pickups", label: `Pickup Orders (${pickups.length})` },
            ...(!simpleMode ? [{ id: "batches" as TabKey, label: `Expiry & Batches (${batches.length})` }] : []),
            { id: "movements", label: `Sales & Stock Log (${movements.length})` },
            { id: "pricing", label: `Pricing & Discounts (${discounts.length})` },
            ...(!simpleMode ? [{ id: "categories" as TabKey, label: `Restock Rules (${categories.length})` }] : []),
            { id: "verification", label: `Settings & Staff` },
          ] as { id: TabKey; label: string }[]
        ).map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={`min-h-[44px] px-4 py-2 rounded-lg font-semibold ${
              simpleMode ? "text-sm" : "text-xs"
            } ${
              tab === t.id ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-700 hover:bg-slate-200"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "pickups" && (
        <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
          <h3 className="text-sm font-bold text-slate-900">Incoming Customer Pickup Lists</h3>
          {pickups.map((pk) => (
            <div key={pk.id} className="p-3 rounded-lg border border-slate-200 text-xs space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-bold text-slate-900">
                  {pk.store_name} · #{pk.id.slice(0, 8)} (Est. ₹{pk.estimated_total})
                </span>
                <span className="px-2 py-0.5 rounded bg-blue-100 text-blue-800 font-semibold uppercase">
                  {pk.status}
                </span>
              </div>
              <div className="space-y-1 text-slate-600">
                {(pk.items || []).map((i: any) => (
                  <div key={i.id}>
                    {i.product_name} × <b>{i.requested_qty}</b>{" "}
                    <span className="text-[11px] text-slate-500">
                      (Sellable: {i.available_stock ?? i.current_stock ?? "N/A"} · Status: {i.item_status})
                    </span>
                  </div>
                ))}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {pk.status === "packing" && (
                  <DepotOrderButton
                    label="Mark Ready for Pickup"
                    doneLabel="Ready for Pickup"
                    doneMessage={`Pickup #${pk.id.slice(0, 8)} marked ready for customer collection.`}
                    className="!max-w-[240px]"
                    onOrder={() => updateRetailerPickupStatus(pk.id, "ready")}
                    onSuccess={() => void loadAll()}
                  />
                )}
                {["accepted", "packing", "ready", "collected", "declined"].map((st) => (
                  <button
                    key={st}
                    onClick={async () => {
                      await updateRetailerPickupStatus(pk.id, st);
                      await loadAll();
                    }}
                    className="px-2.5 py-1 rounded bg-slate-100 hover:bg-slate-200 font-semibold capitalize"
                  >
                    Mark {st}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {tab === "batches" && (
        <div className="bg-white p-5 rounded-xl border border-slate-200 overflow-x-auto">
          <h3 className="text-sm font-bold text-slate-900 mb-3">Batch & Expiry Tracking (FEFO Priority)</h3>
          <table className="w-full text-xs text-left">
            <thead className="text-slate-500 border-b border-slate-200">
              <tr>
                <th className="py-2 pr-3">Batch</th>
                <th className="py-2 pr-3">Store</th>
                <th className="py-2 pr-3">Product</th>
                <th className="py-2 pr-3">Qty</th>
                <th className="py-2 pr-3">Expiry</th>
                <th className="py-2 pr-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {batches.map((b) => (
                <tr key={b.id}>
                  <td className="py-2 pr-3 font-mono">{b.batch_code}</td>
                  <td className="py-2 pr-3">{b.store_name}</td>
                  <td className="py-2 pr-3 font-semibold">{b.product_name}</td>
                  <td className="py-2 pr-3">{b.quantity}</td>
                  <td className="py-2 pr-3">{b.expiry_date || "N/A"}</td>
                  <td className="py-2 pr-3">
                    <span
                      className={`px-2 py-0.5 rounded font-semibold ${
                        b.status === "expired"
                          ? "bg-rose-100 text-rose-800"
                          : b.status === "near_expiry"
                          ? "bg-amber-100 text-amber-800"
                          : "bg-emerald-100 text-emerald-800"
                      }`}
                    >
                      {b.status} {b.fefo_priority ? "(FEFO)" : ""}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "movements" && (
        <div className="bg-white p-5 rounded-xl border border-slate-200 overflow-x-auto">
          <h3 className="text-sm font-bold text-slate-900 mb-3">Stock Movement Audit Trail</h3>
          <table className="w-full text-xs text-left">
            <thead className="text-slate-500 border-b border-slate-200">
              <tr>
                <th className="py-2 pr-3">Store</th>
                <th className="py-2 pr-3">Product</th>
                <th className="py-2 pr-3">Type</th>
                <th className="py-2 pr-3">Delta</th>
                <th className="py-2 pr-3">Reason</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {movements.map((m) => (
                <tr key={m.id}>
                  <td className="py-2 pr-3">{m.store_name}</td>
                  <td className="py-2 pr-3 font-semibold">{m.product_name}</td>
                  <td className="py-2 pr-3 uppercase">{m.movement_type}</td>
                  <td className="py-2 pr-3 font-bold">{m.quantity_delta}</td>
                  <td className="py-2 pr-3 text-slate-600">{m.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "pricing" && (
        <div className="space-y-4">
          <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
            <h3 className="text-sm font-bold text-slate-900">Smart Discount Recommendations (Approval Required)</h3>
            {discounts.map((d) => (
              <div key={d.id} className="p-3 rounded-lg border border-slate-200 text-xs space-y-1.5">
                <div className="flex justify-between">
                  <span className="font-bold">
                    {d.product_name} @ {d.store_name} — {d.recommended_discount_pct}% OFF
                  </span>
                  <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-800 font-semibold uppercase">
                    {d.status} {d.is_published ? "(PUBLISHED)" : ""}
                  </span>
                </div>
                <div className="text-slate-600">
                  Price ₹{d.current_price} · Cost ₹{d.purchase_cost} · Exp. Margin {d.expected_margin_pct}% ·{" "}
                  {d.reasoning}
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={async () => {
                      await decideDiscount(d.id, "approved", true);
                      await loadAll();
                    }}
                    className="px-3 py-1 rounded bg-emerald-600 text-white font-semibold"
                  >
                    Approve & Publish
                  </button>
                  <button
                    onClick={async () => {
                      await decideDiscount(d.id, "rejected", false);
                      await loadAll();
                    }}
                    className="px-3 py-1 rounded bg-slate-200 text-slate-800 font-semibold"
                  >
                    Reject
                  </button>
                </div>
              </div>
            ))}
          </div>

          <div className="bg-white p-5 rounded-xl border border-slate-200 overflow-x-auto">
            <h3 className="text-sm font-bold text-slate-900 mb-3">Price Records & Margin Guardrails</h3>
            <table className="w-full text-xs text-left">
              <thead className="text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="py-2 pr-3">Store</th>
                  <th className="py-2 pr-3">Product</th>
                  <th className="py-2 pr-3">Selling</th>
                  <th className="py-2 pr-3">Cost</th>
                  <th className="py-2 pr-3">Min Acceptable</th>
                  <th className="py-2 pr-3">Discount</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {prices.slice(0, 15).map((p) => (
                  <tr key={p.id}>
                    <td className="py-2 pr-3">{p.store_name}</td>
                    <td className="py-2 pr-3 font-semibold">{p.product_name}</td>
                    <td className="py-2 pr-3">₹{p.selling_price}</td>
                    <td className="py-2 pr-3">₹{p.purchase_cost}</td>
                    <td className="py-2 pr-3">₹{p.min_acceptable_price}</td>
                    <td className="py-2 pr-3">{p.discount_pct}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "categories" && (
        <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
          <h3 className="text-sm font-bold text-slate-900">Configurable Custom Restock Categories</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
            {categories.map((c) => (
              <div key={c.id} className="p-3 rounded-lg border border-slate-200">
                <div className="font-bold text-slate-900">{c.name}</div>
                <div className="text-slate-600 mt-0.5">
                  Interval: Every <b>{c.preferred_interval_days} days</b> · Supplier: {c.supplier_name} (Lead:{" "}
                  {c.supplier_lead_time_days}d)
                </div>
              </div>
            ))}
          </div>
          {restockTrends.length > 0 && (
            <div className="pt-3 border-t border-slate-100">
              <h4 className="text-xs font-bold text-slate-800 mb-2">Planned vs Actual Restock Trends</h4>
              <div className="space-y-1.5 text-xs">
                {restockTrends.slice(0, 8).map((rt: any, idx: number) => (
                  <div key={idx} className="flex justify-between p-2 rounded bg-slate-50 border border-slate-200">
                    <span className="font-semibold">{rt.product_name}</span>
                    <span className="text-slate-600">
                      Planned: {rt.planned_date} · Actual: {rt.actual_date || "Pending"} ·{" "}
                      {rt.supplier_confirmed ? "Confirmed" : "Estimated"}
                      {rt.avg_interval_days ? ` · Avg Interval: ${rt.avg_interval_days}d` : ""}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {tab === "verification" && (
        <div className="space-y-4">
          {opMsg && (
            <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800">
              {opMsg}
            </div>
          )}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                setOpMsg(null);
                setError(null);
                try {
                  const res = await createRetailerStore({
                    name: newStoreName.trim(),
                    region: newStoreRegion,
                    address: newStoreAddress.trim(),
                    business_category: newStoreCategory.trim(),
                    contact_phone: newStorePhone.trim(),
                    opening_hours: newStoreHours.trim(),
                  });
                  setOpMsg(`Store "${res.name}" created (status: ${res.verification_status}).`);
                  setNewStoreName("");
                  setNewStoreAddress("");
                  loadedTabsRef.current.delete("verification");
                  await loadAll();
                } catch (err: any) {
                  setError(getApiErrorMessage(err, "Unable to create store."));
                }
              }}
              className="bg-white p-5 rounded-xl border border-slate-200 space-y-3"
            >
              <h3 className="text-sm font-bold text-slate-900">Add New Store</h3>
              <div className="grid grid-cols-2 gap-2">
                <input
                  required
                  value={newStoreName}
                  onChange={(e) => setNewStoreName(e.target.value)}
                  placeholder="Store name"
                  aria-label="New store name"
                  className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
                />
                <select
                  value={newStoreRegion}
                  onChange={(e) => setNewStoreRegion(e.target.value)}
                  aria-label="New store region"
                  className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
                >
                  {["North", "South", "West", "East", "Central"].map((r) => (
                    <option key={r} value={r}>{r}</option>
                  ))}
                </select>
              </div>
              <input
                required
                value={newStoreAddress}
                onChange={(e) => setNewStoreAddress(e.target.value)}
                placeholder="Full street address & city"
                aria-label="New store address"
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
              <div className="grid grid-cols-3 gap-2">
                <input
                  value={newStoreCategory}
                  onChange={(e) => setNewStoreCategory(e.target.value)}
                  placeholder="Category"
                  aria-label="Store business category"
                  className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
                />
                <input
                  value={newStorePhone}
                  onChange={(e) => setNewStorePhone(e.target.value)}
                  placeholder="Phone"
                  aria-label="Store contact phone"
                  className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
                />
                <input
                  value={newStoreHours}
                  onChange={(e) => setNewStoreHours(e.target.value)}
                  placeholder="Hours"
                  aria-label="Store operating hours"
                  className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
                />
              </div>
              <button
                type="submit"
                className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold"
              >
                Create Store
              </button>
            </form>

            <form
              onSubmit={async (e) => {
                e.preventDefault();
                const targetStore = docStoreId || verifications[0]?.store_id;
                if (!targetStore || !docFile) return;
                setOpMsg(null);
                setError(null);
                try {
                  const res = await uploadVerificationDocument(targetStore, docType, docFile);
                  setOpMsg(`Uploaded verification document (${res.documents_count} total on file).`);
                  setDocFile(null);
                  loadedTabsRef.current.delete("verification");
                  await loadAll();
                } catch (err: any) {
                  setError(getApiErrorMessage(err, "Document upload failed."));
                }
              }}
              className="bg-white p-5 rounded-xl border border-slate-200 space-y-3"
            >
              <h3 className="text-sm font-bold text-slate-900">Upload Verification Document (Private MinIO)</h3>
              <div className="grid grid-cols-2 gap-2">
                <select
                  value={docStoreId || verifications[0]?.store_id || ""}
                  onChange={(e) => setDocStoreId(e.target.value)}
                  aria-label="Select store for document upload"
                  className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
                >
                  {verifications.map((v) => (
                    <option key={v.store_id} value={v.store_id}>{v.store_name}</option>
                  ))}
                </select>
                <input
                  value={docType}
                  onChange={(e) => setDocType(e.target.value)}
                  placeholder="Document type (e.g. GST Certificate)"
                  aria-label="Verification document type"
                  className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
                />
              </div>
              <input
                type="file"
                accept=".pdf,.png,.jpg,.jpeg,.webp"
                aria-label="Choose verification document file"
                onChange={(e) => setDocFile(e.target.files?.[0] || null)}
                className="text-xs text-slate-600"
              />
              <button
                type="submit"
                disabled={!docFile || verifications.length === 0}
                className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold disabled:opacity-50"
              >
                Upload Document
              </button>
            </form>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
              <h3 className="text-sm font-bold text-slate-900">Store Verifications & Staff</h3>
              {verifications.map((v) => (
                <div key={v.store_id} className="p-3 rounded-lg border border-slate-200 text-xs">
                  <div className="font-bold">{v.store_name}</div>
                  <div className="text-emerald-700 font-semibold uppercase">{v.status}</div>
                  <div className="text-slate-600">{v.verification_badge_note}</div>
                </div>
              ))}
              <h4 className="text-xs font-bold text-slate-700 pt-2">Authorized Staff ({staff.length})</h4>
              {staff.map((s) => (
                <div key={s.id} className="p-2 rounded bg-slate-50 border border-slate-200 text-xs flex justify-between">
                  <span>
                    {s.staff_name} ({s.staff_email})
                  </span>
                  <span className="font-semibold">{s.role}</span>
                </div>
              ))}
            </div>

            <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
              <h3 className="text-sm font-bold text-slate-900">Store Highlight Suggestions</h3>
              {highlights.map((h) => (
                <div key={h.id} className="p-3 rounded-lg border border-slate-200 text-xs space-y-1.5">
                  <div className="font-bold">
                    {h.product_name} @ {h.store_name} ({h.highlight_type})
                  </div>
                  <div className="text-slate-600">{h.reason}</div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={async () => {
                        await decideHighlight(h.id, "approved", true);
                        await loadAll();
                      }}
                      className="px-2.5 py-1 rounded bg-blue-600 text-white font-semibold"
                    >
                      Approve & Pin
                    </button>
                    <span className="text-slate-500 uppercase">{h.status}</span>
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
