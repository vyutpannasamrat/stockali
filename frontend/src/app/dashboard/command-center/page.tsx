"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Activity, AlertTriangle, Cpu, Database, FlaskConical, Network } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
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
  const [abc, setAbc] = useState<any>(null);
  const [health, setHealth] = useState<any>(null);
  const [anomalies, setAnomalies] = useState<any>(null);
  const [obs, setObs] = useState<any>(null);
  const [recon, setRecon] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [runningPipeline, setRunningPipeline] = useState(false);
  const [pipelineMsg, setPipelineMsg] = useState<string | null>(null);

  const loadData = () => {
    Promise.all([
      getAbcXyz(),
      getInventoryHealth(),
      getAnomalies(),
      getObservabilityStatus(),
      getSparkReconciliation(),
    ])
      .then(([a, h, an, o, r]) => {
        setAbc(a);
        setHealth(h);
        setAnomalies(an);
        setObs(o);
        setRecon(r);
      })
      .catch(() => setErr("Sign in as retailer1 or admin1 on /login to load live DS & Big Data telemetry."));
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
      title="V3 Intelligence Command Center"
      subtitle="Unified Data Science (ABC-XYZ, Lost Demand, Anomalies), Big Data Observatory (Kafka/MinIO/Spark/GraphX) & Decision Intelligence"
    >
      {err && <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-sm">{err}</div>}

      {/* Module Directory */}
      <div className="bg-white p-4 rounded-xl border border-slate-200">
        <div className="text-xs font-bold text-slate-700 mb-2 flex items-center gap-1.5">
          <Cpu className="w-4 h-4 text-blue-600" /> Integrated Intelligence Modules
        </div>
        <div className="flex flex-wrap gap-1.5">
          {MODULES.map((m) => (
            <Link
              key={m.name}
              href={m.href}
              className="px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 text-[11px] font-semibold text-slate-700"
            >
              {m.name}
            </Link>
          ))}
        </div>
      </div>

      {/* Data Engineering Observatory */}
      {obs && (
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <div className="bg-white p-4 rounded-xl border border-slate-200">
            <div className="text-[11px] font-semibold text-slate-500 uppercase flex items-center gap-1">
              <Database className="w-3.5 h-3.5 text-blue-600" /> MinIO Lakehouse
            </div>
            <div className="text-lg font-bold text-slate-900 mt-1">
              {obs.minio?.connected ? "Connected" : "Offline"}
            </div>
            <div className="text-xs text-slate-500 mt-0.5">
              Bronze/Silver/Gold + {recon?.spark_ml_feature_objects || 0} ML + {recon?.spark_m5_benchmark_objects || 0} M5
            </div>
          </div>

          <div className="bg-white p-4 rounded-xl border border-slate-200">
            <div className="text-[11px] font-semibold text-slate-500 uppercase flex items-center gap-1">
              <Activity className="w-3.5 h-3.5 text-emerald-600" /> Kafka + Apicurio
            </div>
            <div className="text-lg font-bold text-slate-900 mt-1">
              {obs.kafka?.connected ? "Healthy" : "Offline"}
            </div>
            <div className="text-xs text-slate-500 mt-0.5">
              {obs.apicurio?.artifacts?.length || 0} schemas · DLQ: {obs.dlq_total ?? 0}
            </div>
          </div>

          <div className="bg-white p-4 rounded-xl border border-slate-200">
            <div className="text-[11px] font-semibold text-slate-500 uppercase flex items-center gap-1">
              <FlaskConical className="w-3.5 h-3.5 text-purple-600" /> Spark 4.3.0 Reconciliation
            </div>
            <div className="text-lg font-bold text-slate-900 mt-1">
              {recon?.sales_reconciliation?.units_match ? "100% Matched" : "Sync Needed"}
            </div>
            <div className="text-xs text-slate-500 mt-0.5">
              Units: {recon?.sales_reconciliation?.spark_units_total ?? "N/A"} · Rev diff:{" "}
              {recon?.sales_reconciliation?.revenue_diff ?? "N/A"}
            </div>
          </div>

          <div className="bg-white p-4 rounded-xl border border-slate-200">
            <div className="text-[11px] font-semibold text-slate-500 uppercase flex items-center gap-1">
              <Network className="w-3.5 h-3.5 text-amber-600" /> GraphX Scala 2.13
            </div>
            <div className="text-lg font-bold text-slate-900 mt-1">3 Networks Live</div>
            <Link href="/dashboard/graph-explorer" className="text-xs text-blue-600 hover:underline mt-0.5 inline-block">
              Open Interactive Graph Explorer →
            </Link>
          </div>
        </div>
      )}

      {/* Pipeline Automation & Run History */}
      {obs && (
        <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-slate-900">Pipeline Automation & Recent Runs</h3>
              <p className="text-xs text-slate-500">
                Scheduler: {obs.scheduler?.enabled ? `Enabled (${obs.scheduler.interval_seconds}s)` : "Manual / On-demand"} ·
                Last status: <span className="font-semibold text-slate-700">{obs.scheduler?.last_status || "idle"}</span>
              </p>
            </div>
            <button
              onClick={handleRunPipeline}
              disabled={runningPipeline}
              className="px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 disabled:opacity-50 text-white text-xs font-semibold"
            >
              {runningPipeline ? "Running..." : "Run Pipeline Cycle"}
            </button>
          </div>
          {pipelineMsg && (
            <div className="p-2.5 rounded-lg bg-blue-50 border border-blue-200 text-xs text-blue-800">{pipelineMsg}</div>
          )}
          <div className="max-h-48 overflow-y-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="py-1.5 pr-3">Pipeline</th>
                  <th className="py-1.5 pr-3">Stage</th>
                  <th className="py-1.5 pr-3">Status</th>
                  <th className="py-1.5 pr-3">In / Out</th>
                  <th className="py-1.5 pr-3">Started</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(obs.recent_runs || []).slice(0, 6).map((r: any) => (
                  <tr key={r.id}>
                    <td className="py-1.5 pr-3 font-semibold">{r.pipeline_name}</td>
                    <td className="py-1.5 pr-3">{r.stage}</td>
                    <td className="py-1.5 pr-3">
                      <span className={`px-2 py-0.5 rounded font-semibold ${r.status === "succeeded" ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}`}>
                        {r.status}
                      </span>
                    </td>
                    <td className="py-1.5 pr-3">{r.records_in} / {r.records_out}</td>
                    <td className="py-1.5 pr-3 text-slate-500">{new Date(r.started_at).toLocaleString()}</td>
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
          <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
            <h3 className="text-sm font-bold text-slate-900">ABC–XYZ Revenue & Demand-Variability Segmentation</h3>
            <div className="flex flex-wrap gap-2 text-xs">
              {Object.entries(abc.matrix_counts || {}).map(([seg, cnt]: [string, any]) => (
                <span key={seg} className="px-2.5 py-1 rounded bg-slate-100 font-semibold">
                  {seg}: {cnt} SKUs
                </span>
              ))}
            </div>
            <div className="max-h-64 overflow-y-auto">
              <table className="w-full text-xs text-left">
                <thead className="text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="py-1.5 pr-3">Product</th>
                    <th className="py-1.5 pr-3">Revenue</th>
                    <th className="py-1.5 pr-3">CV</th>
                    <th className="py-1.5 pr-3">Segment</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(abc.items || []).slice(0, 12).map((it: any) => (
                    <tr key={it.product_id}>
                      <td className="py-1.5 pr-3 font-semibold">{it.name}</td>
                      <td className="py-1.5 pr-3">₹{it.total_revenue.toLocaleString()}</td>
                      <td className="py-1.5 pr-3">{it.cv}</td>
                      <td className="py-1.5 pr-3 font-bold text-blue-700">{it.segment}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {health && (
          <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
            <h3 className="text-sm font-bold text-slate-900">Store Benchmarking & Estimated Lost Demand</h3>
            <table className="w-full text-xs text-left">
              <thead className="text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="py-1.5 pr-3">Store</th>
                  <th className="py-1.5 pr-3">Observed Sales</th>
                  <th className="py-1.5 pr-3">OOS SKUs</th>
                  <th className="py-1.5 pr-3">Est. Lost Rev</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(health.store_benchmarks || []).map((sb: any) => (
                  <tr key={sb.store_id}>
                    <td className="py-1.5 pr-3 font-semibold">{sb.store_name}</td>
                    <td className="py-1.5 pr-3">₹{sb.observed_revenue.toLocaleString()}</td>
                    <td className="py-1.5 pr-3">{sb.oos_listings}</td>
                    <td className="py-1.5 pr-3 text-rose-700 font-semibold">₹{sb.est_lost_revenue.toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="text-[11px] text-slate-500">{health.note}</p>
          </div>
        )}
      </div>

      {/* Inventory Anomalies */}
      {anomalies && (
        <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-2">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-600" /> Inventory & Demand Anomaly Detection (
            {anomalies.anomaly_count})
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs">
            {(anomalies.anomalies || []).slice(0, 8).map((a: any, i: number) => (
              <div key={i} className="p-2.5 rounded-lg bg-amber-50/50 border border-amber-200">
                <div className="font-bold text-slate-900">
                  [{a.severity.toUpperCase()}] {a.product_name} @ {a.store_name}
                </div>
                <div className="text-slate-600">{a.detail}</div>
              </div>
            ))}
            {anomalies.anomaly_count === 0 && <p className="text-xs text-slate-500">No inventory anomalies detected.</p>}
          </div>
        </div>
      )}
    </AppShell>
  );
}
