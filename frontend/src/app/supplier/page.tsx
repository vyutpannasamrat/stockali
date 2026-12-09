"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, PackageCheck, Truck, XCircle } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { EmptyState, ErrorBanner } from "@/components/ui/FeedbackStates";
import { decideSupplierOrder, getApiErrorMessage, getSupplierOrders } from "@/lib/api";

export default function SupplierPortalPage() {
  const [orders, setOrders] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getSupplierOrders();
      setOrders(res?.orders || []);
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to load supplier restock orders."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function handleDecision(id: string, decision: "accept" | "reject" | "dispatch" | "delivered") {
    setBusyId(id);
    setError(null);
    try {
      await decideSupplierOrder(id, decision);
      await load();
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to update order status."));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <AppShell title="Supplier Order Portal" subtitle="Review, accept, dispatch, and confirm retailer restock orders">
      {error && <ErrorBanner message={error} onRetry={load} />}
      {loading ? (
        <div className="bg-white p-6 rounded-xl border border-slate-200 text-sm text-slate-500">Loading restock orders...</div>
      ) : orders.length === 0 ? (
        <EmptyState title="No restock orders" description="Retailer restock orders assigned to suppliers will appear here." />
      ) : (
        <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3 font-semibold">Store</th>
                <th className="px-4 py-3 font-semibold">Product (SKU)</th>
                <th className="px-4 py-3 font-semibold">Qty</th>
                <th className="px-4 py-3 font-semibold">Planned Date</th>
                <th className="px-4 py-3 font-semibold">Status</th>
                <th className="px-4 py-3 font-semibold">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {orders.map((o) => (
                <tr key={o.id}>
                  <td className="px-4 py-3 font-medium text-slate-900">{o.store_name}</td>
                  <td className="px-4 py-3 text-slate-700">{o.product_name} ({o.sku})</td>
                  <td className="px-4 py-3 font-semibold">{o.ordered_qty}</td>
                  <td className="px-4 py-3 text-slate-600">{o.planned_restock_date || "—"}</td>
                  <td className="px-4 py-3">
                    <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-800 font-semibold uppercase">{o.decision}</span>
                  </td>
                  <td className="px-4 py-3 flex flex-wrap gap-1.5">
                    <button disabled={busyId === o.id} onClick={() => handleDecision(o.id, "accept")} className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50">
                      <CheckCircle2 className="w-3.5 h-3.5" /> Accept
                    </button>
                    <button disabled={busyId === o.id} onClick={() => handleDecision(o.id, "dispatch")} className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-amber-600 text-white hover:bg-amber-700 disabled:opacity-50">
                      <Truck className="w-3.5 h-3.5" /> Dispatch
                    </button>
                    <button disabled={busyId === o.id} onClick={() => handleDecision(o.id, "delivered")} className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-emerald-600 text-white hover:bg-emerald-700 disabled:opacity-50">
                      <PackageCheck className="w-3.5 h-3.5" /> Delivered
                    </button>
                    <button disabled={busyId === o.id} onClick={() => handleDecision(o.id, "reject")} className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-red-600 text-white hover:bg-red-700 disabled:opacity-50">
                      <XCircle className="w-3.5 h-3.5" /> Reject
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </AppShell>
  );
}
