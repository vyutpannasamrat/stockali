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
import { compareModels, getFeatureImportance } from "@/lib/api";

export default function ResearchPage() {
  const [data, setData] = useState<any>(null);
  const [featImp, setFeatImp] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function load() {
      setLoading(true);
      try {
        const [cmp, fi] = await Promise.all([
          compareModels(),
          getFeatureImportance("F2", "lgbm"),
        ]);
        setData(cmp);
        setFeatImp((fi.features || []).slice(0, 12));
      } finally {
        setLoading(false);
      }
    }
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
      <ResearchDisclaimer />

      {loading || !data ? (
        <div className="h-64 bg-slate-200 rounded-xl animate-pulse" />
      ) : (
        <>
          {/* Primary Research Comparison Cards */}
          <div className="grid sm:grid-cols-2 gap-4">
            {data.f2_vs_f0_plus_summary.map((row: any) => (
              <div
                key={row.model_name}
                className="bg-white p-5 rounded-xl border border-slate-200 space-y-2"
              >
                <div className="text-xs font-semibold uppercase tracking-wider text-blue-600">
                  Primary Comparison · {row.model_name.toUpperCase()} (F2 vs F0+)
                </div>
                <div className="grid grid-cols-3 gap-3 pt-1">
                  <div>
                    <div className="text-xs text-slate-500">F0+ WAPE</div>
                    <div className="text-xl font-bold text-slate-900">
                      {row.f0_plus_wape.toFixed(2)}%
                    </div>
                  </div>
                  <div>
                    <div className="text-xs text-slate-500">F2 WAPE</div>
                    <div className="text-xl font-bold text-slate-900">
                      {row.f2_wape.toFixed(2)}%
                    </div>
                  </div>
                  <div>
                    <div className="text-xs text-slate-500">Rel. Δ vs F0+</div>
                    <div
                      className={`text-xl font-bold ${
                        (row.wape_delta_pct || 0) > 0 ? "text-emerald-600" : "text-amber-700"
                      }`}
                    >
                      {row.wape_delta_pct !== null
                        ? `${row.wape_delta_pct > 0 ? "+" : ""}${row.wape_delta_pct.toFixed(2)}%`
                        : "—"}
                    </div>
                  </div>
                </div>
                <p className="text-xs text-slate-500 pt-1">
                  Honest observation: On this synthetic dataset where the target is observed
                  (inventory-censored) sales, F0+ inventory features drive the primary WAPE gain
                  over F0, while F2 unmet-demand deltas are reported transparently as measured.
                </p>
              </div>
            ))}
          </div>

          {/* Charts */}
          <div className="grid lg:grid-cols-2 gap-6">
            <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
              <h2 className="font-semibold text-slate-900">WAPE (%) by Signal Tier (Lower is Better)</h2>
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={tierChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="tier" />
                    <YAxis domain={[30, 45]} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="XGBoost" fill="#2563eb" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="LightGBM" fill="#0d9488" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
              <h2 className="font-semibold text-slate-900">Top Feature Importance (LightGBM · F2)</h2>
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={featImp} layout="vertical" margin={{ left: 40 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" tick={{ fontSize: 11 }} />
                    <YAxis type="category" dataKey="feature" width={140} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="importance" fill="#6366f1" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Full Experiment Table */}
          <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs text-slate-500 border-b border-slate-200">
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
              <tbody className="divide-y divide-slate-100">
                {data.experiments.map((e: any) => (
                  <tr key={e.id}>
                    <td className="px-4 py-2.5 font-semibold text-blue-700">{e.model_tier}</td>
                    <td className="px-4 py-2.5 font-mono text-xs">{e.model_name}</td>
                    <td className="px-4 py-2.5 text-right">{e.horizon_days}d</td>
                    <td className="px-4 py-2.5 text-right font-semibold">{e.wape.toFixed(2)}%</td>
                    <td className="px-4 py-2.5 text-right text-xs text-slate-500">
                      {e.ci_lower !== null ? `[${e.ci_lower.toFixed(2)}, ${e.ci_upper.toFixed(2)}]` : "—"}
                    </td>
                    <td className="px-4 py-2.5 text-right">{e.mase.toFixed(3)}</td>
                    <td className="px-4 py-2.5 text-right font-mono text-xs">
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
            <div className="bg-white rounded-xl border border-emerald-200 overflow-x-auto">
              <div className="px-5 py-4 bg-emerald-50/70 border-b border-emerald-200 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-semibold text-slate-900">
                    Real-World Benchmark: Kaggle M5 Retail Sales (F0 Only)
                  </h2>
                  <p className="text-xs text-slate-600">{data.m5_note}</p>
                </div>
                <span className="px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-900 text-xs font-semibold border border-emerald-300">
                  REAL M5 DATA (is_synthetic=false)
                </span>
              </div>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs text-slate-500 border-b border-slate-200">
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
                <tbody className="divide-y divide-slate-100">
                  {data.m5_experiments.map((e: any) => (
                    <tr key={e.id}>
                      <td className="px-4 py-2.5 text-xs font-medium text-emerald-800">Kaggle M5</td>
                      <td className="px-4 py-2.5 font-semibold text-blue-700">{e.model_tier}</td>
                      <td className="px-4 py-2.5 font-mono text-xs">{e.model_name}</td>
                      <td className="px-4 py-2.5 text-right">{e.n_series}</td>
                      <td className="px-4 py-2.5 text-right font-semibold">{e.wape.toFixed(2)}%</td>
                      <td className="px-4 py-2.5 text-right text-xs text-slate-500">
                        {e.ci_lower !== null ? `[${e.ci_lower.toFixed(2)}, ${e.ci_upper.toFixed(2)}]` : "—"}
                      </td>
                      <td className="px-4 py-2.5 text-right">{e.mase.toFixed(3)}</td>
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
