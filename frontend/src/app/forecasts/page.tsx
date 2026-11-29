"use client";

import React, { useEffect, useState } from "react";
import { Play } from "lucide-react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/layout/AppShell";
import { ResearchDisclaimer } from "@/components/synthetic-badge";
import {
  generateForecasts,
  getProducts,
  getStoreForecasts,
  getStoreSales,
  getStores,
} from "@/lib/api";

export default function ForecastsPage() {
  const [stores, setStores] = useState<any[]>([]);
  const [products, setProducts] = useState<any[]>([]);
  const [storeId, setStoreId] = useState("");
  const [productId, setProductId] = useState("");
  const [tier, setTier] = useState("F2");
  const [modelName, setModelName] = useState("lgbm");
  const [chartData, setChartData] = useState<any[]>([]);
  const [running, setRunning] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    async function init() {
      const [st, pr] = await Promise.all([getStores(), getProducts({ limit: 50 })]);
      setStores(st);
      setProducts(pr);
      if (st.length && pr.length) {
        setStoreId(st[0].id);
        setProductId(pr[0].id);
      }
    }
    init();
  }, []);

  useEffect(() => {
    if (!storeId || !productId) return;
    async function loadSeries() {
      const [sales, forecasts] = await Promise.all([
        getStoreSales(storeId, { product_id: productId, days: 28 }),
        getStoreForecasts(storeId, {
          product_id: productId,
          model_tier: tier,
          model_name: modelName,
        }),
      ]);

      const merged: any[] = [];
      for (const s of sales) {
        merged.push({
          date: s.sale_date,
          observed_sales: s.units_sold,
        });
      }
      for (const f of forecasts) {
        merged.push({
          date: f.forecast_date,
          predicted_units: f.predicted_units,
          confidence_range: [f.confidence_lower ?? 0, f.confidence_upper ?? f.predicted_units],
        });
      }
      setChartData(merged);
    }
    loadSeries();
  }, [storeId, productId, tier, modelName]);

  async function handleGenerate() {
    setRunning(true);
    setMsg(null);
    try {
      const res = await generateForecasts({ horizon_days: 7, run_evaluation: true });
      setMsg(
        `Generated ${res.forecasts_generated} forecasts and ${res.experiments_recorded} experiments.`
      );
      // Trigger reload
      const current = productId;
      setProductId("");
      setTimeout(() => setProductId(current), 50);
    } catch (e: any) {
      setMsg(e?.response?.data?.detail || "Sign in as retailer or admin to run ML pipeline.");
    } finally {
      setRunning(false);
    }
  }

  const total7d = chartData.reduce((acc, d) => acc + (d.predicted_units || 0), 0);

  return (
    <AppShell
      title="7-Day Demand Forecasting"
      subtitle="Observed sales (historical) vs estimated demand (7-day horizon) per signal tier"
    >
      <div className="bg-white p-4 rounded-xl border border-slate-200 flex flex-wrap gap-3 items-center justify-between">
        <div className="flex flex-wrap gap-2.5">
          <select
            value={storeId}
            onChange={(e) => setStoreId(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
          >
            {stores.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>

          <select
            value={productId}
            onChange={(e) => setProductId(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
          >
            {products.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>

          <select
            value={tier}
            onChange={(e) => setTier(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
          >
            {["F0", "F0+", "F1", "F2", "F3"].map((t) => (
              <option key={t} value={t}>
                Tier {t}
              </option>
            ))}
          </select>

          <select
            value={modelName}
            onChange={(e) => setModelName(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
          >
            <option value="lgbm">LightGBM</option>
            <option value="xgboost">XGBoost</option>
          </select>
        </div>

        <button
          onClick={handleGenerate}
          disabled={running}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium disabled:opacity-50"
        >
          <Play className="w-4 h-4" />
          {running ? "Training Models..." : "Re-run ML Pipeline"}
        </button>
      </div>

      {msg && (
        <div className="p-3 rounded-lg bg-blue-50 border border-blue-200 text-xs text-blue-800">
          {msg}
        </div>
      )}

      <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-semibold text-slate-900">
              Observed Sales vs 7-Day Forecast ({modelName.toUpperCase()} · {tier})
            </h2>
            <p className="text-xs text-slate-500">
              Shaded band shows heuristic ±1.645σ residual interval (not a probabilistic quantile).
            </p>
          </div>
          <div className="text-right">
            <div className="text-xs text-slate-500">7-Day Total Estimated Demand</div>
            <div className="text-xl font-bold text-blue-600">{total7d.toFixed(1)} units</div>
          </div>
        </div>

        <div className="h-80 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="date" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Legend />
              <Area
                type="monotone"
                dataKey="confidence_range"
                fill="#dbeafe"
                stroke="none"
                name="Residual Interval"
              />
              <Line
                type="monotone"
                dataKey="observed_sales"
                stroke="#16a34a"
                strokeWidth={2}
                dot={false}
                name="Observed Sales"
              />
              <Line
                type="monotone"
                dataKey="predicted_units"
                stroke="#2563eb"
                strokeWidth={2.5}
                name="Estimated Demand (Forecast)"
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>

      <ResearchDisclaimer />
    </AppShell>
  );
}
