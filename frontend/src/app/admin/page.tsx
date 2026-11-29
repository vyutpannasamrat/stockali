"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { getAdminOverview, getHealth } from "@/lib/api";

export default function AdminPage() {
  const [overview, setOverview] = useState<any>(null);
  const [health, setHealth] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      const h = await getHealth().catch(() => null);
      setHealth(h);
      try {
        const ov = await getAdminOverview();
        setOverview(ov);
      } catch (e: any) {
        setError(
          e?.response?.data?.detail ||
            "Administrator role required. Sign in as admin1 (password: stockali123)."
        );
      }
    }
    load();
  }, []);

  return (
    <AppShell
      title="Administrator & Data Quality Audit"
      subtitle="Platform statistics, PostGIS database health, and synthetic bot-filter monitoring"
    >
      {health && (
        <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-2">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-slate-900">System &amp; PostGIS Health</h2>
            <span className="px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-800 text-xs font-semibold">
              {health.status}
            </span>
          </div>
          <div className="text-xs text-slate-600 font-mono">
            PostGIS: {health.database?.postgis} · Uptime: {health.uptime_seconds}s
          </div>
        </div>
      )}

      {error ? (
        <div className="p-5 rounded-xl bg-amber-50 border border-amber-200 text-sm text-amber-900">
          {error}
        </div>
      ) : overview ? (
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {Object.entries(overview.counts).map(([k, v]) => (
            <div key={k} className="bg-white p-4 rounded-xl border border-slate-200">
              <div className="text-xs text-slate-500 uppercase">{k.replace(/_/g, " ")}</div>
              <div className="text-2xl font-bold text-slate-900 mt-1">{String(v)}</div>
            </div>
          ))}
          <div className="bg-white p-4 rounded-xl border border-slate-200">
            <div className="text-xs text-slate-500 uppercase">Bot Filter Rate</div>
            <div className="text-2xl font-bold text-blue-600 mt-1">
              {overview.data_quality.bot_filter_rate_pct}%
            </div>
          </div>
        </div>
      ) : null}
    </AppShell>
  );
}
