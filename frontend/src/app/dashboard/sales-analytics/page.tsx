"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import CorbelDashboard, {
  type CorbelLiveTelemetry,
  type CorbelPickupOrder,
} from "@/components/ui/corbel-sales-dashboard";
import { ErrorBanner } from "@/components/ui/FeedbackStates";
import {
  getApiErrorMessage,
  getDashboard,
  getRetailerPickups,
  getStores,
  isForbiddenError,
  updateRetailerPickupStatus,
} from "@/lib/api";

export default function SalesAnalyticsStudioPage() {
  const [ownerName, setOwnerName] = useState("STOCKALI Retailer");
  const [stores, setStores] = useState<any[]>([]);
  const [storeId, setStoreId] = useState("");
  const [telemetry, setTelemetry] = useState<CorbelLiveTelemetry | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [forbidden, setForbidden] = useState(false);

  const load = useCallback(async (sid?: string) => {
    setLoading(true);
    setError(null);
    setForbidden(false);
    try {
      const [dash, storesRes, pickupsRes] = await Promise.all([
        getDashboard(sid || undefined),
        getStores(),
        getRetailerPickups().catch(() => []),
      ]);
      setStores(storesRes || []);

      const filteredPickups = (pickupsRes || []).filter((p: any) =>
        sid ? p.store_id === sid : true,
      );
      const pendingPickupsCount = filteredPickups.filter(
        (p: any) =>
          p.status === "submitted" || p.status === "accepted" || p.status === "packing",
      ).length;

      const pickupOrders: CorbelPickupOrder[] = filteredPickups.map((p: any) => ({
        id: String(p.id),
        customer: p.customer_username || p.customer_name || "Customer",
        storeName: p.store_name || "Local Store",
        items: Array.isArray(p.items) ? p.items.length : Number(p.item_count || 1),
        totalInr: Number(p.estimated_total || p.total_amount || 0),
        status: String(p.status || "submitted"),
        placedAt: p.created_at,
      }));

      const k = dash?.kpis ?? {};
      setTelemetry({
        weeklyRevenueInr: Number(k.weekly_revenue || 0),
        dailySalesUnits: Number(k.daily_sales_units || 0),
        weeklySalesUnits: Number(k.weekly_sales_units || 0),
        totalProducts: Number(k.total_products || 0),
        lowStockProducts: Number(k.low_stock_products || 0),
        stockoutProducts: Number(k.stockout_products || 0),
        pendingPickupsCount,
        salesTrend30d: Array.isArray(dash?.sales_trend_30d) ? dash.sales_trend_30d : [],
        pickupOrders,
        onAdvancePickup: async (id: string, nextStatus: string) => {
          await updateRetailerPickupStatus(id, nextStatus);
          await load(sid);
        },
      });
    } catch (err) {
      setForbidden(isForbiddenError(err));
      setError(getApiErrorMessage(err, "Sign in as a retailer or admin to view sales analytics."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const u = localStorage.getItem("stockali_username");
    if (u) setOwnerName(u);
    load();
  }, [load]);

  const activeStoreName =
    stores.find((s) => s.id === storeId)?.name || "STOCKALI Sales & Pickup Analytics";

  return (
    <AppShell
      title="Sales & Pickup Analytics"
      subtitle="Observed store revenue (INR), 30-day sales trend & pickup fulfillment queue"
      theme="operational"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 bg-white p-4 rounded-xl border border-slate-200">
        <div className="flex flex-wrap items-center gap-3">
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-blue-600 hover:underline"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Store Overview
          </Link>
          <select
            aria-label="Filter analytics by store"
            value={storeId}
            onChange={(e) => {
              setStoreId(e.target.value);
              load(e.target.value);
            }}
            className="min-h-[40px] rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-900"
          >
            <option value="">All My Stores</option>
            {stores.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name} ({s.region})
              </option>
            ))}
          </select>
        </div>
      </div>

      {error && (
        <ErrorBanner message={error} isForbidden={forbidden} onRetry={() => load(storeId)} />
      )}

      {loading && !telemetry ? (
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-32 rounded-xl bg-slate-200 animate-pulse" />
          ))}
        </div>
      ) : telemetry ? (
        <CorbelDashboard
          embedded
          storeName={activeStoreName}
          ownerName={ownerName}
          palette="ocean"
          theme="light"
          telemetry={telemetry}
        />
      ) : null}
    </AppShell>
  );
}
