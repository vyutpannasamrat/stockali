"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { ClipboardList, PackageCheck, Plus, Send } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { EmptyState, ErrorBanner } from "@/components/ui/FeedbackStates";
import { useI18n } from "@/lib/i18n";
import {
  cancelCustomerPickup,
  createShoppingList,
  deleteShoppingList,
  getApiErrorMessage,
  getCustomerPickups,
  getProducts,
  getShoppingLists,
  getStores,
  isForbiddenError,
  removeShoppingListItem,
  respondToSubstitution,
  submitShoppingList,
  updateShoppingList,
} from "@/lib/api";

function ShoppingTabSync({ onTab }: { onTab: (t: "lists" | "orders") => void }) {
  const searchParams = useSearchParams();
  useEffect(() => {
    onTab(searchParams.get("tab") === "orders" ? "orders" : "lists");
  }, [searchParams, onTab]);
  return null;
}

export default function ShoppingListsPage() {
  const { t } = useI18n();
  const [activeTab, setActiveTab] = useState<"lists" | "orders">("lists");
  const [stores, setStores] = useState<any[]>([]);
  const [products, setProducts] = useState<any[]>([]);
  const [lists, setLists] = useState<any[]>([]);
  const [pickups, setPickups] = useState<any[]>([]);

  const [storeId, setStoreId] = useState("");
  const [productId, setProductId] = useState("");
  const [qty, setQty] = useState(1);
  const [title, setTitle] = useState("My Store Pickup List");
  const [notes, setNotes] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [forbidden, setForbidden] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (typeof window !== "undefined" && window.location.search.includes("tab=orders")) {
      setActiveTab("orders");
    }
  }, []);

  async function load() {
    setLoading(true);
    setError(null);
    setForbidden(false);
    try {
      const [st, pr] = await Promise.all([getStores(), getProducts({ limit: 50 })]);
      setStores(st);
      setProducts(pr);
      if (!storeId && st.length) setStoreId(st[0].id);
      if (!productId && pr.length) setProductId(pr[0].id);
      try {
        const [sl, pk] = await Promise.all([getShoppingLists(), getCustomerPickups()]);
        setLists(sl);
        setPickups(pk);
      } catch (authErr) {
        setForbidden(isForbiddenError(authErr));
        setError("Sign in as a customer to create shopping lists and track pickup orders.");
      }
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to load stores and products."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleCreateList(e: React.FormEvent) {
    e.preventDefault();
    if (!storeId || !productId) return;
    await createShoppingList({
      store_id: storeId,
      title,
      shopkeeper_notes: notes || undefined,
      allow_substitutions: true,
      items: [{ product_id: productId, quantity: qty }],
    });
    setMsg("Store-specific shopping list created.");
    await load();
  }

  return (
    <AppShell
      title={activeTab === "orders" ? t("shopping.ordersTitle") : t("shopping.title")}
      subtitle="Build a store list, submit for pickup, and pay directly at the shop"
    >
      <Suspense fallback={null}>
        <ShoppingTabSync onTab={setActiveTab} />
      </Suspense>
      <div className="flex gap-2 border-b border-slate-200 pb-3" role="tablist" aria-label="Shopping and orders tabs">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "lists"}
          onClick={() => setActiveTab("lists")}
          className={`min-h-[44px] px-4 py-2 rounded-lg text-sm font-semibold ${
            activeTab === "lists"
              ? "bg-blue-600 text-white"
              : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-50"
          }`}
        >
          {t("shopping.listsTab")} ({lists.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "orders"}
          onClick={() => setActiveTab("orders")}
          className={`min-h-[44px] px-4 py-2 rounded-lg text-sm font-semibold ${
            activeTab === "orders"
              ? "bg-blue-600 text-white"
              : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-50"
          }`}
        >
          {t("shopping.ordersTab")} ({pickups.length})
        </button>
      </div>

      {error && <ErrorBanner message={error} isForbidden={forbidden} onRetry={load} />}

      {msg && (
        <div role="status" className="p-3 rounded-xl bg-blue-50 border border-blue-200 text-blue-900 text-sm font-medium">
          {msg}
        </div>
      )}

      {/* Create Shopping List */}
      {activeTab === "lists" && (
      <form onSubmit={handleCreateList} className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
        <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
          <Plus className="w-4 h-4 text-blue-600" /> Create Store-Specific Shopping List
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-5 gap-3 text-xs">
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="List title"
            className="border border-slate-200 rounded-lg px-2.5 py-2"
          />
          <select
            aria-label="Select store for shopping list"
            value={storeId}
            onChange={(e) => setStoreId(e.target.value)}
            className="border border-slate-200 rounded-lg px-2.5 py-2"
          >
            {stores.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
          <select
            aria-label="Select product for shopping list"
            value={productId}
            onChange={(e) => setProductId(e.target.value)}
            className="border border-slate-200 rounded-lg px-2.5 py-2"
          >
            {products.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} (₹{p.unit_price})
              </option>
            ))}
          </select>
          <input
            aria-label="Item quantity"
            type="number"
            min={1}
            max={50}
            value={qty}
            onChange={(e) => setQty(Number(e.target.value) || 1)}
            className="border border-slate-200 rounded-lg px-2.5 py-2"
          />
          <button
            type="submit"
            className="px-4 py-2 rounded-lg bg-slate-900 text-white font-semibold hover:bg-slate-800"
          >
            Create Draft List
          </button>
        </div>
        <input
          type="text"
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          placeholder="Optional note for shopkeeper (e.g., acceptable substitutions)..."
          className="w-full text-xs border border-slate-200 rounded-lg px-3 py-1.5"
        />
      </form>
      )}

      <div className="grid grid-cols-1 gap-4">
        {/* Shopping Lists */}
        {activeTab === "lists" && (
        <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <ClipboardList className="w-4 h-4 text-blue-600" /> Shopping Lists ({lists.length})
          </h3>
          {loading ? (
            <div className="h-24 rounded-lg bg-slate-100 animate-pulse" />
          ) : lists.length === 0 ? (
            <EmptyState
              title="No shopping lists yet"
              description="Create a list above to reserve items at a nearby store."
            />
          ) : null}
          {lists.map((sl) => (
            <div key={sl.id} className="p-3 rounded-lg border border-slate-200 text-xs space-y-2">
              <div className="flex items-center justify-between">
                <div>
                  <span className="font-bold text-slate-900">{sl.title}</span> ·{" "}
                  <span className="text-slate-500">{sl.store_name}</span>
                </div>
                <span className="px-2 py-0.5 rounded bg-slate-100 font-semibold uppercase">{sl.status}</span>
              </div>
              <div className="space-y-1 text-slate-600">
                {(sl.items || []).map((it: any) => (
                  <div key={it.id} className="flex items-center justify-between gap-2">
                    <span>
                      {it.product_name} × <b>{it.quantity}</b>
                    </span>
                    {sl.status === "draft" && (
                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={async () => {
                            const updatedItems = (sl.items || []).map((x: any) => ({
                              product_id: x.product_id,
                              quantity: x.id === it.id ? Math.max(1, x.quantity - 1) : x.quantity,
                            }));
                            await updateShoppingList(sl.id, { items: updatedItems });
                            await load();
                          }}
                          className="px-1.5 py-0.5 rounded border border-slate-300 hover:bg-slate-100"
                        >
                          -
                        </button>
                        <button
                          type="button"
                          onClick={async () => {
                            const updatedItems = (sl.items || []).map((x: any) => ({
                              product_id: x.product_id,
                              quantity: x.id === it.id ? Math.min(100, x.quantity + 1) : x.quantity,
                            }));
                            await updateShoppingList(sl.id, { items: updatedItems });
                            await load();
                          }}
                          className="px-1.5 py-0.5 rounded border border-slate-300 hover:bg-slate-100"
                        >
                          +
                        </button>
                        {(sl.items || []).length > 1 && (
                          <button
                            type="button"
                            onClick={async () => {
                              await removeShoppingListItem(sl.id, it.id);
                              await load();
                            }}
                            className="px-1.5 py-0.5 rounded text-rose-600 hover:bg-rose-50"
                          >
                            Remove
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                ))}
                <div>
                  Est. Total: <b>₹{sl.estimated_total}</b>
                </div>
              </div>
              {sl.status === "draft" && (
                <div className="flex items-center gap-2">
                  <button
                    onClick={async () => {
                      await submitShoppingList(sl.id);
                      setMsg("Submitted shopping list to store for pickup confirmation!");
                      await load();
                    }}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-blue-600 text-white font-semibold"
                  >
                    <Send className="w-3 h-3" /> Submit to Store
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      await deleteShoppingList(sl.id);
                      setMsg("Deleted draft shopping list.");
                      await load();
                    }}
                    className="px-2.5 py-1.5 rounded border border-rose-200 text-rose-600 hover:bg-rose-50 font-semibold"
                  >
                    Delete Draft
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
        )}

        {/* Pickup Requests */}
        {activeTab === "orders" && (
        <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <PackageCheck className="w-4 h-4 text-emerald-600" /> Pickup Orders ({pickups.length})
          </h3>
          {loading ? (
            <div className="h-24 rounded-lg bg-slate-100 animate-pulse" />
          ) : pickups.length === 0 ? (
            <EmptyState
              title="No pickup orders yet"
              description="Submit a shopping list to a store to track your pickup order here."
            />
          ) : null}
          {pickups.map((pk) => (
            <div key={pk.id} className="p-3 rounded-lg border border-slate-200 text-xs space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="font-bold text-slate-900">{pk.store_name}</span>
                <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 font-semibold uppercase">
                  {pk.status}
                </span>
              </div>
              <div className="text-slate-500">
                {pk.store_address} {pk.opening_hours ? `· Hours: ${pk.opening_hours}` : ""}
              </div>
              <div className="text-slate-700">
                {["accepted", "packing", "ready", "collected"].includes(pk.status) ? (
                  <>Confirmed Est. Total: <b>₹{pk.estimated_total}</b></>
                ) : (
                  <>Est. Total: <b>₹{pk.estimated_total}</b></>
                )}{" "}
                · Payment: <b>Pay at Store</b> (No in-app payment)
              </div>
              {pk.status === "submitted" && (
                <div className="px-2.5 py-1.5 rounded bg-amber-50 border border-amber-200 text-amber-900 text-[11px] font-medium">
                  Awaiting store stock confirmation — please wait for store acceptance before visiting.
                </div>
              )}
              <div className="space-y-1 pt-1">
                {(pk.items || []).map((it: any) => (
                  <div key={it.id} className="flex flex-wrap items-center justify-between gap-2 text-[11px] bg-slate-50 px-2 py-1 rounded">
                    <span>
                      {it.product_name} — Req: <b>{it.requested_qty}</b> · Conf: <b>{it.confirmed_qty}</b> ({it.item_status})
                      {it.proposed_substitution ? ` · Sub: ${it.proposed_substitution}` : ""}
                    </span>
                    {it.item_status === "substitution_proposed" && (
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={async () => {
                            await respondToSubstitution(pk.id, it.id, true);
                            await load();
                          }}
                          className="px-2 py-0.5 rounded bg-emerald-600 text-white font-semibold"
                        >
                          Accept Sub
                        </button>
                        <button
                          type="button"
                          onClick={async () => {
                            await respondToSubstitution(pk.id, it.id, false);
                            await load();
                          }}
                          className="px-2 py-0.5 rounded bg-rose-600 text-white font-semibold"
                        >
                          Reject Sub
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
              {pk.shopkeeper_notes && <div className="text-slate-600 italic">Note: {pk.shopkeeper_notes}</div>}
              {!["collected", "cancelled", "expired"].includes(pk.status) && (
                <button
                  onClick={async () => {
                    await cancelCustomerPickup(pk.id);
                    await load();
                  }}
                  className="text-rose-600 hover:underline font-semibold"
                >
                  Cancel Pickup Request
                </button>
              )}
            </div>
          ))}
        </div>
        )}
      </div>
    </AppShell>
  );
}
