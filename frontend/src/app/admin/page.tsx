"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/layout/AppShell";
import { ConfirmDialog, ErrorBanner } from "@/components/ui/FeedbackStates";
import { useI18n } from "@/lib/i18n";
import {
  getAdminAuditLogs,
  getAdminOverview,
  getAdminStaleInventory,
  getAdminSupportRequests,
  getAdminVerifications,
  getApiErrorMessage,
  getHealth,
  getPendingRetailers,
  isForbiddenError,
  mergeAdminCategories,
  purgeCustomerEventsRetention,
  resolveAdminSupportRequest,
  reviewAdminVerification,
  reviewRetailerOnboarding,
  validateAdminCatalog,
} from "@/lib/api";

type AdminTab = "overview" | "verification" | "governance" | "support" | "audit";

export default function AdminPage() {
  const { t } = useI18n();
  const [tab, setTab] = useState<AdminTab>("overview");
  const [overview, setOverview] = useState<any>(null);
  const [health, setHealth] = useState<any>(null);
  const [verifications, setVerifications] = useState<any[]>([]);
  const [pendingRetailers, setPendingRetailers] = useState<any[]>([]);
  const [staleItems, setStaleItems] = useState<any[]>([]);
  const [catalogDq, setCatalogDq] = useState<any>(null);
  const [supportReqs, setSupportReqs] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [srcCat, setSrcCat] = useState("");
  const [dstCat, setDstCat] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [forbidden, setForbidden] = useState(false);
  const [loading, setLoading] = useState(true);
  const [confirmState, setConfirmState] = useState<{
    open: boolean;
    title: string;
    message: string;
    onConfirm: () => Promise<void>;
  } | null>(null);

  async function loadAll() {
    setLoading(true);
    setError(null);
    setForbidden(false);
    const h = await getHealth().catch(() => null);
    setHealth(h);
    try {
      const [ov, vr, pr, st, dq, sp, al] = await Promise.all([
        getAdminOverview(),
        getAdminVerifications(),
        getPendingRetailers(),
        getAdminStaleInventory(),
        validateAdminCatalog(),
        getAdminSupportRequests(),
        getAdminAuditLogs(),
      ]);
      setOverview(ov);
      setVerifications(Array.isArray(vr) ? vr : []);
      setPendingRetailers(Array.isArray(pr) ? pr : []);
      setStaleItems(Array.isArray(st) ? st : Array.isArray(st?.items) ? st.items : []);
      setCatalogDq(dq);
      setSupportReqs(Array.isArray(sp) ? sp : []);
      setAuditLogs(Array.isArray(al) ? al : []);
    } catch (e: any) {
      setForbidden(isForbiddenError(e));
      setError(getApiErrorMessage(e, "Administrator role required. Sign in as admin1 on /login."));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  return (
    <AppShell
      title={t("admin.title")}
      subtitle={t("admin.subtitle")}
    >
      {error && <ErrorBanner message={error} isForbidden={forbidden} onRetry={loadAll} />}
      {confirmState && (
        <ConfirmDialog
          open={confirmState.open}
          title={confirmState.title}
          message={confirmState.message}
          onCancel={() => setConfirmState(null)}
          onConfirm={async () => {
            const fn = confirmState.onConfirm;
            setConfirmState(null);
            await fn();
          }}
        />
      )}
      {msg && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs font-medium text-emerald-800">
          {msg}
        </div>
      )}

      {!error && (
        <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
          {(
            [
              ["overview", t("admin.tabOverview")],
              ["verification", `${t("admin.tabVerification")} (${verifications.length})`],
              ["governance", `${t("admin.tabGovernance")} (${staleItems.length})`],
              ["support", `${t("admin.tabSupport")} (${supportReqs.length})`],
              ["audit", `${t("admin.tabAudit")} (${auditLogs.length})`],
            ] as const
          ).map(([k, label]) => (
            <button
              key={k}
              onClick={() => setTab(k)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold ${
                tab === k ? "bg-slate-900 text-white" : "bg-white border border-slate-200 text-slate-700"
              }`}
            >
              {label}
            </button>
          ))}
          <Link
            href="/admin/workspace"
            className="ml-auto px-3 py-1.5 rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white text-xs font-semibold"
          >
            Ops Workspace (Kanban) →
          </Link>
        </div>
      )}

      {tab === "overview" && (
        <div className="space-y-4">
          {loading && !overview && (
            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {Array.from({ length: 4 }).map((_, i) => (
                <div key={i} className="h-24 bg-slate-200 rounded-xl animate-pulse" />
              ))}
            </div>
          )}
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
          {overview && (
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
          )}
        </div>
      )}

      {tab === "verification" && (
        <div className="space-y-4">
          <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
            <h3 className="text-sm font-bold text-slate-900">Retailer Account Onboarding Applications ({pendingRetailers.length})</h3>
            {pendingRetailers.length === 0 ? (
              <div className="text-xs text-slate-500">No retailer onboarding applications recorded.</div>
            ) : (
              pendingRetailers.map((u) => (
                <div key={u.user_id} className="p-3 rounded-lg border border-slate-200 text-xs flex items-center justify-between gap-3">
                  <div>
                    <span className="font-bold text-slate-900">{u.username}</span> · role: <span className="font-mono">{u.role}</span> · status:{" "}
                    <span className="font-semibold uppercase">{u.retailer_status}</span>
                  </div>
                  <div className="flex gap-2">
                    <button
                      onClick={async () => {
                        await reviewRetailerOnboarding(u.user_id, "approved", "Approved via Admin Portal");
                        setMsg(`Approved retailer '${u.username}'.`);
                        await loadAll();
                      }}
                      className="px-2.5 py-1 rounded bg-emerald-100 hover:bg-emerald-200 text-emerald-800 font-semibold"
                    >
                      Approve
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        setConfirmState({
                          open: true,
                          title: "Reject Retailer Application",
                          message: `Are you sure you want to reject '${u.username}'? Their account will remain restricted to customer access.`,
                          onConfirm: async () => {
                            await reviewRetailerOnboarding(u.user_id, "rejected", "Rejected via Admin Portal");
                            setMsg(`Rejected retailer '${u.username}'.`);
                            await loadAll();
                          },
                        })
                      }
                      className="min-h-[44px] px-3 py-1.5 rounded bg-rose-100 hover:bg-rose-200 text-rose-800 font-semibold"
                    >
                      Reject
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
          <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
            <h3 className="text-sm font-bold text-slate-900">Store Verification &amp; Suspension</h3>
          {verifications.map((v) => (
            <div key={v.store_id} className="p-3 rounded-lg border border-slate-200 text-xs space-y-2">
              <div className="flex items-center justify-between">
                <div>
                  <span className="font-bold text-slate-900">{v.store_name}</span> · {v.region} ·{" "}
                  <span className="text-slate-500">{v.business_category}</span>
                </div>
                <span className="px-2 py-0.5 rounded bg-slate-100 font-semibold uppercase">{v.status}</span>
              </div>
              <div className="text-slate-600">{v.verification_badge_note}</div>
              <div className="flex flex-wrap gap-2">
                {["verified", "additional_docs_requested", "suspended", "rejected"].map((dec) => (
                  <button
                    key={dec}
                    type="button"
                    onClick={() => {
                      const run = async () => {
                        await reviewAdminVerification(v.store_id, dec, `Admin review: ${dec}`);
                        setMsg(`Updated ${v.store_name} to '${dec}'.`);
                        await loadAll();
                      };
                      if (dec === "suspended" || dec === "rejected") {
                        setConfirmState({
                          open: true,
                          title: `Confirm Store ${dec === "suspended" ? "Suspension" : "Rejection"}`,
                          message: `Are you sure you want to mark '${v.store_name}' as ${dec}?`,
                          onConfirm: run,
                        });
                      } else {
                        run();
                      }
                    }}
                    className="min-h-[44px] px-3 py-1.5 rounded bg-slate-100 hover:bg-slate-200 font-semibold capitalize"
                  >
                    {dec.replace(/_/g, " ")}
                  </button>
                ))}
              </div>
            </div>
          ))}
          </div>
        </div>
      )}

      {tab === "governance" && (
        <div className="space-y-4">
          <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3 text-xs">
            <h3 className="text-sm font-bold text-slate-900">
              Catalogue Standards &amp; Category Governance ({catalogDq?.products_with_issues ?? 0} DQ warnings)
            </h3>
            <div className="flex flex-wrap gap-2 items-center">
              <input
                value={srcCat}
                onChange={(e) => setSrcCat(e.target.value)}
                placeholder="Source category"
                className="border border-slate-200 rounded px-2.5 py-1.5"
              />
              <input
                value={dstCat}
                onChange={(e) => setDstCat(e.target.value)}
                placeholder="Target category"
                className="border border-slate-200 rounded px-2.5 py-1.5"
              />
              <button
                type="button"
                onClick={() => {
                  if (!srcCat || !dstCat) return;
                  setConfirmState({
                    open: true,
                    title: "Merge Categories",
                    message: `Reassign all products from '${srcCat}' to '${dstCat}'?`,
                    onConfirm: async () => {
                      const res = await mergeAdminCategories(srcCat, dstCat);
                      setMsg(`Merged '${res.source_category}' -> '${res.target_category}' (${res.reassigned_products} products).`);
                      setSrcCat("");
                      setDstCat("");
                      await loadAll();
                    },
                  });
                }}
                className="min-h-[44px] px-3 py-1.5 rounded bg-slate-900 text-white font-semibold"
              >
                Merge Categories
              </button>
              <button
                type="button"
                onClick={() =>
                  setConfirmState({
                    open: true,
                    title: "Purge Old Event Data",
                    message: "Permanently delete raw customer event rows older than 365 days?",
                    onConfirm: async () => {
                      const res = await purgeCustomerEventsRetention(365);
                      setMsg(`Retention purge (>365d): removed ${res.purged_rows} raw event rows.`);
                      await loadAll();
                    },
                  })
                }
                className="min-h-[44px] px-3 py-1.5 rounded border border-red-300 text-red-700 hover:bg-red-50 font-semibold"
              >
                Run 365d Event Retention Purge
              </button>
            </div>
          </div>
          <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-2 text-xs">
            <h3 className="text-sm font-bold text-slate-900">Stale Inventory Monitor (&gt;48h)</h3>
            {staleItems.slice(0, 12).map((s: any, i: number) => (
              <div key={i} className="p-2 rounded bg-slate-50 border border-slate-200 flex justify-between">
                <span>
                  <b>{s.store_name}</b> — {s.product_name}
                </span>
                <span className="text-amber-700">Stock: {s.current_stock} · Updated: {s.updated_at}</span>
              </div>
            ))}
            {staleItems.length === 0 && <p className="text-slate-500">All listings updated within 48h.</p>}
          </div>
        </div>
      )}

      {tab === "support" && (
        <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3 text-xs">
          <h3 className="text-sm font-bold text-slate-900">Support &amp; Moderation Queue</h3>
          {supportReqs.map((r) => (
            <div key={r.id} className="p-3 rounded-lg border border-slate-200 space-y-1.5">
              <div className="flex justify-between">
                <span className="font-bold text-slate-900">{r.subject}</span>
                <span className="px-2 py-0.5 rounded bg-slate-100 font-semibold uppercase">{r.status}</span>
              </div>
              <div className="text-slate-600">{r.description}</div>
              {r.status !== "resolved" && (
                <button
                  onClick={async () => {
                    await resolveAdminSupportRequest(r.id, "resolved", "Resolved by STOCKALI Admin");
                    setMsg(`Resolved support case '${r.subject}'.`);
                    await loadAll();
                  }}
                  className="px-2.5 py-1 rounded bg-emerald-600 text-white font-semibold"
                >
                  Mark Resolved
                </button>
              )}
            </div>
          ))}
          {supportReqs.length === 0 && <p className="text-slate-500">No support requests.</p>}
        </div>
      )}

      {tab === "audit" && (
        <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-2 text-xs">
          <h3 className="text-sm font-bold text-slate-900">Immutable Administrative Audit Trail</h3>
          {auditLogs.map((a) => (
            <div key={a.id} className="p-2.5 rounded bg-slate-50 border border-slate-200 flex flex-wrap justify-between gap-2">
              <span>
                <b>{a.actor_username}</b> ({a.actor_role}) · <span className="font-mono">{a.action}</span> ·{" "}
                {a.target_type}:{a.target_id}
              </span>
              <span className="text-slate-500">{a.created_at}</span>
            </div>
          ))}
        </div>
      )}
    </AppShell>
  );
}
