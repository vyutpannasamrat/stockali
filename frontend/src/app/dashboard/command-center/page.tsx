"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Activity, AlertTriangle, Cpu, Database, FlaskConical, Network } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { useI18n } from "@/lib/i18n";
import { INTEL_SURFACE } from "@/lib/theme";
import {
  getAbcXyz,
  getAnomalies,
  getInventoryHealth,
  getObservabilityStatus,
  getSparkReconciliation,
  triggerScheduledPipeline,
} from "@/lib/api";

const MODULES = [
  { name: "1. Executive Command Center", href: "/dashboard/command-center" },
  { name: "2. Customer Marketplace Analytics", href: "/marketplace" },
  { name: "3. Geospatial Intelligence", href: "/map" },
  { name: "4. Retailer Intelligence", href: "/dashboard" },
  { name: "5. Inventory Intelligence", href: "/inventory" },
  { name: "6. Demand Intelligence", href: "/signals" },
  { name: "7. Forecasting & ML Lab", href: "/forecasts" },
  { name: "8. Stockout Prediction", href: "/dashboard" },
  { name: "9. Replenishment Intelligence", href: "/replenishment" },
  { name: "10. Discount Intelligence", href: "/retailer/operations" },
  { name: "11. Store Highlight Intelligence", href: "/retailer/operations" },
  { name: "12. Graph Explorer (GraphX)", href: "/dashboard/graph-explorer" },
  { name: "13–17. Data Eng / Kafka / Spark / MinIO / DQ", href: "/dashboard/command-center" },
  { name: "18. Model Performance (F2 vs F0+)", href: "/research" },
  { name: "19. Decision Recommendation Centre", href: "/retailer/operations" },
  { name: "20. Admin Oversight", href: "/admin" },
];

export default function CommandCenterPage() {
  const { t } = useI18n();
  const [abc, setAbc] = useState<any>(null);
  const [health, setHealth] = useState<any>(null);
  const [anomalies, setAnomalies] = useState<any>(null);
  const [obs, setObs] = useState<any>(null);
  const [recon, setRecon] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [runningPipeline, setRunningPipeline] = useState(false);
  const [pipelineMsg, setPipelineMsg] = useState<string | null>(null);

  const loadData = async () => {
    setErr(null);
    const results = await Promise.allSettled([
      getAbcXyz(),
      getInventoryHealth(),
      getAnomalies(),
      getObservabilityStatus(),
      getSparkReconciliation(),
    ]);
    const [a, h, an, o, r] = results;
    if (a.status === "fulfilled") setAbc(a.value);
    if (h.status === "fulfilled") setHealth(h.value);
    if (an.status === "fulfilled") setAnomalies(an.value);
    if (o.status === "fulfilled") setObs(o.value);
    if (r.status === "fulfilled") setRecon(r.value);

    const rejected = results.filter((res): res is PromiseRejectedResult => res.status === "rejected");
    const hasAuthErr = rejected.some(
      (res) => res.reason?.response?.status === 401 || res.reason?.response?.status === 403
    );
    if (hasAuthErr) {
      setErr("Sign in as retailer1 or admin1 on /login to load live DS & Big Data telemetry.");
    } else if (rejected.length === results.length) {
      setErr("Unable to load telemetry services right now. Please retry.");
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleRunPipeline = async () => {
    setRunningPipeline(true);
    setPipelineMsg(null);
    try {
      const res = await triggerScheduledPipeline(true);
      setPipelineMsg(`Pipeline ${res.status} (${res.trigger}) — outbox published: ${res.outbox?.published ?? 0}, consumed: ${res.consumed?.consumed ?? 0}`);
      loadData();
    } catch {
      setPipelineMsg("Failed to trigger pipeline cycle (requires retailer or admin role).");
    } finally {
      setRunningPipeline(false);
    }
  };

  return (
    <AppShell
      title={t("intel.commandTitle")}
      subtitle={t("intel.commandSubtitle")}
    >
      {err && (
        <div className="p-4 rounded-xl bg-amber-950/60 border border-amber-500/40 text-amber-200 text-sm">
          {err}
        </div>
      )}

      {/* Module Directory */}
      <div className={`${INTEL_SURFACE.card} p-4`}>
        <div className="text-xs font-bold text-slate-200 mb-2 flex items-center gap-1.5">
          <Cpu className="w-4 h-4 text-cyan-400" /> Integrated Intelligence Modules
        </div>
        <div className="flex flex-wrap gap-1.5">
          {MODULES.map((m) => (
            <Link
              key={m.name}
              href={m.href}
              className="px-2.5 py-1 rounded-lg bg-slate-950 border border-slate-800 hover:border-cyan-500/50 text-[11px] font-semibold text-slate-200"
            >
              {m.name}
            </Link>
          ))}
        </div>
      </div>

      {/* Data Engineering Observatory */}
      {obs && (
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <div className={`${INTEL_SURFACE.card} p-4`}>
            <div className="text-[11px] font-semibold text-slate-400 uppercase flex items-center gap-1">
              <Database className="w-3.5 h-3.5 text-cyan-400" /> MinIO Lakehouse
            </div>
            <div className="text-lg font-bold text-white mt-1">
              {obs.minio?.connected ? "Connected" : "Offline"}
            </div>
            <div className="text-xs text-slate-400 mt-0.5">
              Bronze/Silver/Gold + {recon?.spark_ml_feature_objects || 0} ML + {recon?.spark_m5_benchmark_objects || 0} M5
            </div>
          </div>

          <div className={`${INTEL_SURFACE.card} p-4`}>
            <div className="text-[11px] font-semibold text-slate-400 uppercase flex items-center gap-1">
              <Activity className="w-3.5 h-3.5 text-emerald-400" /> Kafka + Apicurio
            </div>
            <div className="text-lg font-bold text-white mt-1">
              {obs.kafka?.connected ? "Healthy" : "Offline"}
            </div>
            <div className="text-xs text-slate-400 mt-0.5">
              {obs.apicurio?.artifacts?.length || 0} schemas · DLQ: {obs.dlq_total ?? 0}
            </div>
          </div>

          <div className={`${INTEL_SURFACE.card} p-4`}>
            <div className="text-[11px] font-semibold text-slate-400 uppercase flex items-center gap-1">
              <FlaskConical className="w-3.5 h-3.5 text-blue-400" /> Spark 4.3.0 Reconciliation
            </div>
            <div className="text-lg font-bold text-white mt-1">
              {recon?.sales_reconciliation?.units_match ? "100% Matched" : "Sync Needed"}
            </div>
            <div className="text-xs text-slate-400 mt-0.5">
              Units: {recon?.sales_reconciliation?.spark_units_total ?? "N/A"} · Rev diff:{" "}
              {recon?.sales_reconciliation?.revenue_diff ?? "N/A"}
            </div>
          </div>

          <div className={`${INTEL_SURFACE.card} p-4`}>
            <div className="text-[11px] font-semibold text-slate-400 uppercase flex items-center gap-1">
              <Network className="w-3.5 h-3.5 text-amber-400" /> GraphX Scala 2.13
            </div>
            <div className="text-lg font-bold text-white mt-1">3 Networks Live</div>
            <Link href="/dashboard/graph-explorer" className="text-xs text-cyan-400 hover:underline mt-0.5 inline-block">
              Open Interactive Graph Explorer →
            </Link>
          </div>
        </div>
      )}

      {/* Pipeline Automation & Run History */}
      {obs && (
        <div className={`${INTEL_SURFACE.card} p-5 space-y-3`}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-white">Pipeline Automation & Recent Runs</h3>
              <p className="text-xs text-slate-400">
                Scheduler: {obs.scheduler?.enabled ? `Enabled (${obs.scheduler.interval_seconds}s)` : "Manual / On-demand"} ·
                Last status: <span className="font-semibold text-slate-200">{obs.scheduler?.last_status || "idle"}</span>
              </p>
            </div>
            <button
              onClick={handleRunPipeline}
              disabled={runningPipeline}
              className="min-h-[44px] px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-white text-xs font-semibold"
            >
              {runningPipeline ? "Running..." : "Run Pipeline Cycle"}
            </button>
          </div>
          {pipelineMsg && (
            <div className="p-2.5 rounded-lg bg-cyan-950/60 border border-cyan-500/30 text-xs text-cyan-200">{pipelineMsg}</div>
          )}
          <div className="max-h-48 overflow-y-auto">
            <table className="w-full text-xs text-left">
              <thead className={INTEL_SURFACE.tableHead}>
                <tr>
                  <th className="py-1.5 pr-3">Pipeline</th>
                  <th className="py-1.5 pr-3">Stage</th>
                  <th className="py-1.5 pr-3">Status</th>
                  <th className="py-1.5 pr-3">In / Out</th>
                  <th className="py-1.5 pr-3">Started</th>
                </tr>
              </thead>
              <tbody className={INTEL_SURFACE.tableRow}>
                {(obs.recent_runs || []).slice(0, 6).map((r: any) => (
                  <tr key={r.id}>
                    <td className="py-1.5 pr-3 font-semibold text-slate-100">{r.pipeline_name}</td>
                    <td className="py-1.5 pr-3 text-slate-300">{r.stage}</td>
                    <td className="py-1.5 pr-3">
                      <span className={`px-2 py-0.5 rounded font-semibold ${r.status === "succeeded" || r.status === "success" ? "bg-emerald-950 text-emerald-300 border border-emerald-500/30" : "bg-amber-950 text-amber-300 border border-amber-500/30"}`}>
                        {r.status}
                      </span>
                    </td>
                    <td className="py-1.5 pr-3 text-slate-300">{r.records_in} / {r.records_out}</td>
                    <td className="py-1.5 pr-3 text-slate-400">{new Date(r.started_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* ABC-XYZ + Store Benchmarking */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {abc && (
          <div className={`${INTEL_SURFACE.card} p-5 space-y-3`}>
            <h3 className="text-sm font-bold text-white">ABC–XYZ Revenue & Demand-Variability Segmentation</h3>
            <div className="flex flex-wrap gap-2 text-xs">
              {Object.entries(abc.matrix_counts || {}).map(([seg, cnt]: [string, any]) => (
                <span key={seg} className="px-2.5 py-1 rounded bg-slate-950 border border-slate-800 font-semibold text-slate-200">
                  {seg}: {cnt} SKUs
                </span>
              ))}
            </div>
            <div className="max-h-64 overflow-y-auto">
              <table className="w-full text-xs text-left">
                <thead className={INTEL_SURFACE.tableHead}>
                  <tr>
                    <th className="py-1.5 pr-3">Product</th>
                    <th className="py-1.5 pr-3">Revenue</th>
                    <th className="py-1.5 pr-3">CV</th>
                    <th className="py-1.5 pr-3">Segment</th>
                  </tr>
                </thead>
                <tbody className={INTEL_SURFACE.tableRow}>
                  {(abc.items || []).slice(0, 12).map((it: any) => (
                    <tr key={it.product_id}>
                      <td className="py-1.5 pr-3 font-semibold text-slate-100">{it.name}</td>
                      <td className="py-1.5 pr-3 text-slate-300">₹{it.total_revenue.toLocaleString()}</td>
                      <td className="py-1.5 pr-3 text-slate-300">{it.cv}</td>
                      <td className="py-1.5 pr-3 font-bold text-cyan-400">{it.segment}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {health && (
          <div className={`${INTEL_SURFACE.card} p-5 space-y-3`}>
            <h3 className="text-sm font-bold text-white">Store Benchmarking & Estimated Lost Demand</h3>
            <table className="w-full text-xs text-left">
              <thead className={INTEL_SURFACE.tableHead}>
                <tr>
                  <th className="py-1.5 pr-3">Store</th>
                  <th className="py-1.5 pr-3">Observed Sales</th>
                  <th className="py-1.5 pr-3">OOS SKUs</th>
                  <th className="py-1.5 pr-3">Est. Lost Rev</th>
                </tr>
              </thead>
              <tbody className={INTEL_SURFACE.tableRow}>
                {(health.store_benchmarks || []).map((sb: any) => (
                  <tr key={sb.store_id}>
                    <td className="py-1.5 pr-3 font-semibold text-slate-100">{sb.store_name}</td>
                    <td className="py-1.5 pr-3 text-slate-300">₹{sb.observed_revenue.toLocaleString()}</td>
                    <td className="py-1.5 pr-3 text-slate-300">{sb.oos_listings}</td>
                    <td className="py-1.5 pr-3 text-rose-400 font-semibold">₹{sb.est_lost_revenue.toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="text-[11px] text-slate-400">{health.note}</p>
          </div>
        )}
      </div>

      {/* Inventory Anomalies */}
      {anomalies && (
        <div className={`${INTEL_SURFACE.card} p-5 space-y-2`}>
          <h3 className="text-sm font-bold text-white flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-400" /> Inventory & Demand Anomaly Detection (
            {anomalies.anomaly_count})
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs">
            {(anomalies.anomalies || []).slice(0, 8).map((a: any, i: number) => (
              <div key={i} className="p-2.5 rounded-lg bg-amber-950/40 border border-amber-500/30">
                <div className="font-bold text-amber-200">
                  [{a.severity.toUpperCase()}] {a.product_name} @ {a.store_name}
                </div>
                <div className="text-slate-300">{a.detail}</div>
              </div>
            ))}
            {anomalies.anomaly_count === 0 && <p className="text-xs text-slate-400">No inventory anomalies detected.</p>}
          </div>
        </div>
      )}
    </AppShell>
  );
}
