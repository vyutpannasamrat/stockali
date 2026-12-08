"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import FernlyDashboard, {
  type FernlyAlertItem,
  type FernlyIntelligenceData,
} from "@/components/ui/fernly-project-dashboard";
import { ErrorBanner } from "@/components/ui/FeedbackStates";
import {
  compareModels,
  getApiErrorMessage,
  getInventoryHealth,
  getReplenishment,
  getSignalsSummary,
  getStockoutAlerts,
  isForbiddenError,
} from "@/lib/api";

export default function AdminWorkspacePage() {
  const [userName, setUserName] = useState("STOCKALI Admin");
  const [intelligence, setIntelligence] = useState<FernlyIntelligenceData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [forbidden, setForbidden] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    setForbidden(false);
    try {
      const [healthRes, alertsRes, reorderRes, signalsRes, modelsRes] = await Promise.all([
        getInventoryHealth().catch(() => null),
        getStockoutAlerts().catch(() => []),
        getReplenishment({ only_reorder: true }).catch(() => []),
        getSignalsSummary().catch(() => null),
        compareModels().catch(() => null),
      ]);

      const alerts = Array.isArray(alertsRes) ? alertsRes : [];
      const reorders = Array.isArray(reorderRes) ? reorderRes : [];
      const lowStockCount = alerts.filter((a: any) => a.risk_level !== "critical").length;
      const stockoutCount = alerts.filter((a: any) => a.risk_level === "critical").length;
      const totalProducts = Number(
        healthRes?.total_skus ?? healthRes?.total_products ?? alerts.length + reorders.length,
      );

      const signalTotals = signalsRes?.totals || signalsRes?.by_type || {};
      const signalBars = Object.entries(signalTotals)
        .filter(([, v]) => typeof v === "number")
        .map(([label, count]) => ({ label, count: Number(count) }));
      const totalSignals = signalBars.reduce((acc, b) => acc + b.count, 0);

      const modelRows: { tier: string; wape: number; mase: number }[] = [];
      const rawExperiments = Array.isArray(modelsRes?.experiments)
        ? modelsRes.experiments
        : Array.isArray(modelsRes?.models)
          ? modelsRes.models
          : Array.isArray(modelsRes)
            ? modelsRes
            : [];
      for (const tier of ["F0", "F0+", "F1", "F2", "F3"]) {
        const match =
          rawExperiments.find((e: any) => (e.model_tier || e.tier) === tier && e.model_name === "lgbm") ||
          rawExperiments.find((e: any) => (e.model_tier || e.tier) === tier);
        if (match && typeof match.wape === "number") {
          modelRows.push({
            tier,
            wape: Number(match.wape),
            mase: Number(match.mase ?? 0),
          });
        }
      }
      const f2 = modelRows.find((m) => m.tier === "F2");
      const f0p = modelRows.find((m) => m.tier === "F0+");
      const f2VsF0PlusLiftPct =
        f2 && f0p && f0p.wape > 0 ? ((f0p.wape - f2.wape) / f0p.wape) * 100 : null;

      const tasks: FernlyAlertItem[] = [
        ...alerts.slice(0, 8).map((a: any, idx: number) => ({
          id: `alert-${a.store_id}-${a.product_id}-${idx}`,
          title: a.product_name || "Low Stock SKU",
          storeName: a.store_name || "Store",
          severity: a.risk_level === "critical" ? ("high" as const) : ("med" as const),
          status: a.risk_level === "critical" ? ("todo" as const) : ("progress" as const),
          detail: `On hand: ${a.current_stock ?? 0} / Reorder: ${a.reorder_point ?? 0}`,
        })),
        ...reorders.slice(0, 6).map((r: any, idx: number) => ({
          id: `reorder-${r.store_id}-${r.product_id}-${idx}`,
          title: `Reorder: ${r.product_name || r.sku || "SKU"}`,
          storeName: r.store_name || "Store",
          severity: "med" as const,
          status: "review" as const,
          detail: `Suggested qty: ${r.recommended_qty ?? r.order_qty ?? 0}`,
        })),
      ];

      const highlights = alerts.slice(0, 6).map((a: any, idx: number) => ({
        id: `hl-${idx}`,
        title: a.product_name || "Product",
        subtitle: `${a.store_name || "Store"} · On hand: ${a.current_stock ?? 0}`,
        state: a.risk_level === "critical" ? ("pend" as const) : ("prog" as const),
      }));

      setIntelligence({
        totalProducts,
        lowStockCount,
        stockoutCount,
        reorderCount: reorders.length,
        totalSignals,
        f2VsF0PlusLiftPct,
        models: modelRows,
        signalBars,
        tasks,
        highlights,
      });
    } catch (err) {
      setForbidden(isForbiddenError(err));
      setError(getApiErrorMessage(err, "Unable to load intelligence workspace."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const u = localStorage.getItem("stockali_username");
    if (u) setUserName(u);
    load();
  }, [load]);

  return (
    <AppShell
      title="Operations & Intelligence Workspace"
      subtitle="Inventory health, demand signals, alerts Kanban & F2 vs F0+ model performance"
      theme="operational"
    >
      <div className="flex items-center justify-between bg-white p-3.5 rounded-xl border border-slate-200">
        <Link
          href="/admin"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-blue-600 hover:underline"
        >
          <ArrowLeft className="w-3.5 h-3.5" /> Back to Admin &amp; Quality
        </Link>
        <span className="text-xs text-slate-500">Live STOCKALI Ops &amp; Intelligence</span>
      </div>

      {error && <ErrorBanner message={error} isForbidden={forbidden} onRetry={load} />}

      {loading && !intelligence ? (
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-32 rounded-xl bg-slate-200 animate-pulse" />
          ))}
        </div>
      ) : intelligence ? (
        <FernlyDashboard
          embedded
          accent="#2563eb"
          workspaceName="STOCKALI Ops"
          userName={userName}
          theme="light"
          intelligence={intelligence}
        />
      ) : null}
    </AppShell>
  );
}
