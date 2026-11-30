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
import { EmptyState, ErrorBanner } from "@/components/ui/FeedbackStates";
import { useI18n } from "@/lib/i18n";
import { INTEL_CHART, INTEL_SURFACE } from "@/lib/theme";
import {
  generateForecasts,
  getApiErrorMessage,
  getProducts,
  getRetailerVerification,
  getStoreForecasts,
  getStoreSales,
  getStores,
  isForbiddenError,
} from "@/lib/api";

export default function ForecastsPage() {
  const { t } = useI18n();
  const [stores, setStores] = useState<any[]>([]);
  const [products, setProducts] = useState<any[]>([]);
  const [storeId, setStoreId] = useState("");
  const [productId, setProductId] = useState("");
  const [tier, setTier] = useState("F2");
  const [modelName, setModelName] = useState("lgbm");
  const [chartData, setChartData] = useState<any[]>([]);
  const [loadingSeries, setLoadingSeries] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [forbidden, setForbidden] = useState(false);
  const [running, setRunning] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    async function init() {
      try {
        const [authStores, allStores, pr] = await Promise.all([
          getRetailerVerification().catch(() => []),
          getStores(),
          getProducts({ limit: 50 }),
        ]);
        const mappedAuth = (authStores || []).map((v: any) => ({
          id: v.store_id,
          name: v.store_name,
        }));
        const st = mappedAuth.length > 0 ? mappedAuth : allStores;
        setStores(st);
        setProducts(pr);
        if (st.length && pr.length) {
          setStoreId(st[0].id);
          setProductId(pr[0].id);
        }
      } catch (err) {
        setForbidden(isForbiddenError(err));
        setError(getApiErrorMessage(err, "Unable to load stores and products."));
      }
    }
    init();
  }, []);

  useEffect(() => {
    if (!storeId || !productId) return;
    async function loadSeries() {
      setLoadingSeries(true);
      setError(null);
      setForbidden(false);
      try {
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
      } catch (err) {
        setForbidden(isForbiddenError(err));
        setError(getApiErrorMessage(err, "Sign in as Retailer or Admin to view store forecasts."));
      } finally {
        setLoadingSeries(false);
      }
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
      title={t("intel.forecastsTitle")}
      subtitle={t("intel.forecastsSubtitle")}
    >
      <div className={`${INTEL_SURFACE.card} p-4 flex flex-wrap gap-3 items-center justify-between`}>
        <div className="flex flex-wrap gap-2.5">
          <select
            aria-label="Select store"
            value={storeId}
            onChange={(e) => setStoreId(e.target.value)}
            className={INTEL_SURFACE.input}
          >
            {stores.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>

          <select
            aria-label="Select product"
            value={productId}
            onChange={(e) => setProductId(e.target.value)}
            className={INTEL_SURFACE.input}
          >
            {products.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>

          <select
            aria-label="Select signal tier"
            value={tier}
            onChange={(e) => setTier(e.target.value)}
            className={INTEL_SURFACE.input}
          >
            {["F0", "F0+", "F1", "F2", "F3"].map((t) => (
              <option key={t} value={t}>
                Tier {t}
              </option>
            ))}
          </select>

          <select
            aria-label="Select forecasting model"
            value={modelName}
            onChange={(e) => setModelName(e.target.value)}
            className={INTEL_SURFACE.input}
          >
            <option value="lgbm">LightGBM</option>
            <option value="xgboost">XGBoost</option>
          </select>
        </div>

        <button
          onClick={handleGenerate}
          disabled={running}
          className="min-h-[44px] inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-sm font-semibold disabled:opacity-50"
        >
          <Play className="w-4 h-4" />
          {running ? t("intel.trainingModels") : t("intel.rerunMl")}
        </button>
      </div>

      {error && <ErrorBanner dark message={error} isForbidden={forbidden} />}

      {msg && (
        <div className="p-3 rounded-lg bg-cyan-950/60 border border-cyan-500/30 text-xs text-cyan-200">
          {msg}
        </div>
      )}

      {loadingSeries ? (
        <div className="h-80 bg-slate-900 border border-slate-800 rounded-xl animate-pulse" />
      ) : chartData.length === 0 && !error ? (
        <EmptyState
          dark
          title="No forecast data for this selection"
          description="Select another store or product, or run the ML pipeline to generate 7-day forecasts."
        />
      ) : (
      <div className={`${INTEL_SURFACE.card} p-5 space-y-3`}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-semibold text-white">
              Observed Sales vs 7-Day Forecast ({modelName.toUpperCase()} · {tier})
            </h2>
            <p className="text-xs text-slate-400">
              Shaded band shows heuristic ±1.645σ residual interval (not a probabilistic quantile).
            </p>
          </div>
          <div className="text-right">
            <div className="text-xs text-slate-400">7-Day Total Estimated Demand</div>
            <div className="text-xl font-bold text-cyan-400">{total7d.toFixed(1)} units</div>
          </div>
        </div>

        <div className="h-80 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke={INTEL_CHART.grid} />
              <XAxis dataKey="date" tick={{ fontSize: 11, fill: INTEL_CHART.axis }} stroke={INTEL_CHART.grid} />
              <YAxis tick={{ fontSize: 11, fill: INTEL_CHART.axis }} stroke={INTEL_CHART.grid} />
              <Tooltip contentStyle={INTEL_CHART.tooltipStyle} />
              <Legend wrapperStyle={{ color: "#cbd5e1", fontSize: "12px" }} />
              <Area
                type="monotone"
                dataKey="confidence_range"
                fill="#1e3a8a"
                fillOpacity={0.45}
                stroke="none"
                name="Residual Interval"
              />
              <Line
                type="monotone"
                dataKey="observed_sales"
                stroke="#34d399"
                strokeWidth={2}
                dot={false}
                name="Observed Sales"
              />
              <Line
                type="monotone"
                dataKey="predicted_units"
                stroke="#38bdf8"
                strokeWidth={2.5}
                name="Estimated Demand (Forecast)"
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>
      )}

      <ResearchDisclaimer dark />
    </AppShell>
  );
}
