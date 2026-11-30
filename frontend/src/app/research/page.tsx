"use client";

import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/layout/AppShell";
import { ResearchDisclaimer } from "@/components/synthetic-badge";
import { EmptyState, ErrorBanner } from "@/components/ui/FeedbackStates";
import { INTEL_CHART, INTEL_SURFACE } from "@/lib/theme";
import { compareModels, getApiErrorMessage, getFeatureImportance } from "@/lib/api";

export default function ResearchPage() {
  const [data, setData] = useState<any>(null);
  const [featImp, setFeatImp] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [cmp, fi] = await Promise.all([
        compareModels(),
        getFeatureImportance("F2", "lgbm"),
      ]);
      setData(cmp);
      setFeatImp((fi.features || []).slice(0, 12));
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to load model evaluation results."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  const tierChartData = ["F0", "F0+", "F1", "F2", "F3"].map((tier) => {
    const xgb = data?.experiments?.find(
      (e: any) => e.model_tier === tier && e.model_name === "xgboost"
    );
    const lgb = data?.experiments?.find(
      (e: any) => e.model_tier === tier && e.model_name === "lgbm"
    );
    return {
      tier,
      XGBoost: xgb?.wape ?? null,
      LightGBM: lgb?.wape ?? null,
    };
  });

  return (
    <AppShell
      title="Research Evaluation: F2 vs F0+"
      subtitle="Rolling-origin cross-validation (7-day horizon, 4 folds) across signal tiers F0 through F3"
    >
      <ResearchDisclaimer dark />

      {error && <ErrorBanner dark message={error} onRetry={load} />}

      {loading ? (
        <div className="h-64 bg-slate-900 border border-slate-800 rounded-xl animate-pulse" />
      ) : !data ? (
        !error && (
          <EmptyState
            dark
            title="No evaluation experiments recorded"
            description="Run the ML pipeline from /forecasts to generate F0–F3 model comparisons."
          />
        )
      ) : (
        <>
          {/* Primary Research Comparison Cards */}
          <div className="grid sm:grid-cols-2 gap-4">
            {data.f2_vs_f0_plus_summary.map((row: any) => (
              <div
                key={row.model_name}
                className={`${INTEL_SURFACE.card} p-5 space-y-2`}
              >
                <div className="text-xs font-semibold uppercase tracking-wider text-cyan-400">
                  Primary Comparison · {row.model_name.toUpperCase()} (F2 vs F0+)
                </div>
                <div className="grid grid-cols-3 gap-3 pt-1">
                  <div>
                    <div className="text-xs text-slate-400">F0+ WAPE</div>
                    <div className="text-xl font-bold text-white">
                      {row.f0_plus_wape.toFixed(2)}%
                    </div>
                  </div>
                  <div>
                    <div className="text-xs text-slate-400">F2 WAPE</div>
                    <div className="text-xl font-bold text-white">
                      {row.f2_wape.toFixed(2)}%
                    </div>
                  </div>
                  <div>
                    <div className="text-xs text-slate-400">Rel. Δ vs F0+</div>
                    <div
                      className={`text-xl font-bold ${
                        (row.wape_delta_pct || 0) > 0 ? "text-emerald-400" : "text-amber-400"
                      }`}
                    >
                      {row.wape_delta_pct !== null
                        ? `${row.wape_delta_pct > 0 ? "+" : ""}${row.wape_delta_pct.toFixed(2)}%`
                        : "—"}
                    </div>
                  </div>
                </div>
                <p className="text-xs text-slate-400 pt-1">
                  Honest observation: On this synthetic dataset where the target is observed
                  (inventory-censored) sales, F0+ inventory features drive the primary WAPE gain
                  over F0, while F2 unmet-demand deltas are reported transparently as measured.
                </p>
              </div>
            ))}
          </div>

          {/* Charts */}
          <div className="grid lg:grid-cols-2 gap-6">
            <div className={`${INTEL_SURFACE.card} p-5 space-y-3`}>
              <h2 className="font-semibold text-white">WAPE (%) by Signal Tier (Lower is Better)</h2>
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={tierChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke={INTEL_CHART.grid} />
                    <XAxis dataKey="tier" tick={{ fontSize: 11, fill: INTEL_CHART.axis }} stroke={INTEL_CHART.grid} />
                    <YAxis domain={[30, 45]} tick={{ fontSize: 11, fill: INTEL_CHART.axis }} stroke={INTEL_CHART.grid} />
                    <Tooltip contentStyle={INTEL_CHART.tooltipStyle} />
                    <Legend wrapperStyle={{ color: "#cbd5e1", fontSize: "12px" }} />
                    <Bar dataKey="XGBoost" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="LightGBM" fill="#2dd4bf" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className={`${INTEL_SURFACE.card} p-5 space-y-3`}>
              <h2 className="font-semibold text-white">Top Feature Importance (LightGBM · F2)</h2>
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={featImp} layout="vertical" margin={{ left: 40 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke={INTEL_CHART.grid} />
                    <XAxis type="number" tick={{ fontSize: 11, fill: INTEL_CHART.axis }} stroke={INTEL_CHART.grid} />
                    <YAxis type="category" dataKey="feature" width={140} tick={{ fontSize: 11, fill: INTEL_CHART.axis }} stroke={INTEL_CHART.grid} />
                    <Tooltip contentStyle={INTEL_CHART.tooltipStyle} />
                    <Bar dataKey="importance" fill="#60a5fa" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Full Experiment Table */}
          <div className={`${INTEL_SURFACE.card} overflow-x-auto`}>
            <table className="w-full text-sm text-left">
              <thead className={INTEL_SURFACE.tableHead}>
                <tr>
                  <th className="px-4 py-3">Tier</th>
                  <th className="px-4 py-3">Model</th>
                  <th className="px-4 py-3 text-right">Horizon</th>
                  <th className="px-4 py-3 text-right">WAPE (%)</th>
                  <th className="px-4 py-3 text-right">95% Bootstrap CI</th>
                  <th className="px-4 py-3 text-right">MASE</th>
                  <th className="px-4 py-3 text-right">Rel. Impr. vs F0+</th>
                </tr>
              </thead>
              <tbody className={INTEL_SURFACE.tableRow}>
                {data.experiments.map((e: any) => (
                  <tr key={e.id} className="hover:bg-slate-800/40">
                    <td className="px-4 py-2.5 font-semibold text-cyan-400">{e.model_tier}</td>
                    <td className="px-4 py-2.5 font-mono text-xs text-slate-200">{e.model_name}</td>
                    <td className="px-4 py-2.5 text-right text-slate-300">{e.horizon_days}d</td>
                    <td className="px-4 py-2.5 text-right font-semibold text-white">{e.wape.toFixed(2)}%</td>
                    <td className="px-4 py-2.5 text-right text-xs text-slate-400">
                      {e.ci_lower !== null ? `[${e.ci_lower.toFixed(2)}, ${e.ci_upper.toFixed(2)}]` : "—"}
                    </td>
                    <td className="px-4 py-2.5 text-right text-slate-300">{e.mase.toFixed(3)}</td>
                    <td className="px-4 py-2.5 text-right font-mono text-xs text-slate-200">
                      {e.relative_wape_improvement !== null
                        ? `${e.relative_wape_improvement > 0 ? "+" : ""}${e.relative_wape_improvement.toFixed(2)}%`
                        : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Kaggle M5 Real-World Benchmark (F0 Only) */}
          {data.m5_experiments && data.m5_experiments.length > 0 && (
            <div className="bg-slate-900 rounded-xl border border-emerald-500/30 overflow-x-auto">
              <div className="px-5 py-4 bg-emerald-950/50 border-b border-emerald-500/30 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-semibold text-white">
                    Real-World Benchmark: Kaggle M5 Retail Sales (F0 Only)
                  </h2>
                  <p className="text-xs text-emerald-200/80">{data.m5_note}</p>
                </div>
                <span className="px-2.5 py-0.5 rounded-full bg-emerald-950 text-emerald-300 text-xs font-semibold border border-emerald-500/40">
                  REAL M5 DATA (is_synthetic=false)
                </span>
              </div>
              <table className="w-full text-sm text-left">
                <thead className={INTEL_SURFACE.tableHead}>
                  <tr>
                    <th className="px-4 py-3">Dataset</th>
                    <th className="px-4 py-3">Tier</th>
                    <th className="px-4 py-3">Model</th>
                    <th className="px-4 py-3 text-right">Series</th>
                    <th className="px-4 py-3 text-right">WAPE (%)</th>
                    <th className="px-4 py-3 text-right">95% Bootstrap CI</th>
                    <th className="px-4 py-3 text-right">MASE</th>
                  </tr>
                </thead>
                <tbody className={INTEL_SURFACE.tableRow}>
                  {data.m5_experiments.map((e: any) => (
                    <tr key={e.id} className="hover:bg-slate-800/40">
                      <td className="px-4 py-2.5 text-xs font-medium text-emerald-400">Kaggle M5</td>
                      <td className="px-4 py-2.5 font-semibold text-cyan-400">{e.model_tier}</td>
                      <td className="px-4 py-2.5 font-mono text-xs text-slate-200">{e.model_name}</td>
                      <td className="px-4 py-2.5 text-right text-slate-300">{e.n_series}</td>
                      <td className="px-4 py-2.5 text-right font-semibold text-white">{e.wape.toFixed(2)}%</td>
                      <td className="px-4 py-2.5 text-right text-xs text-slate-400">
                        {e.ci_lower !== null ? `[${e.ci_lower.toFixed(2)}, ${e.ci_upper.toFixed(2)}]` : "—"}
                      </td>
                      <td className="px-4 py-2.5 text-right text-slate-300">{e.mase.toFixed(3)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </AppShell>
  );
}
