export const INTELLIGENCE_ROUTES = [
  "/forecasts",
  "/signals",
  "/research",
  "/dashboard/command-center",
  "/dashboard/graph-explorer",
] as const;

export function isIntelligenceRoute(pathname: string): boolean {
  return INTELLIGENCE_ROUTES.some(
    (route) => pathname === route || pathname.startsWith(route + "/")
  );
}

export const INTEL_SURFACE = {
  card: "bg-slate-900 border border-slate-800 rounded-xl text-slate-100",
  subcard: "bg-slate-950/70 border border-slate-800 rounded-lg text-slate-200",
  input:
    "min-h-[44px] px-3 py-2 rounded-lg border border-slate-700 bg-slate-950 text-sm text-slate-100 focus:outline-none focus:ring-2 focus:ring-cyan-500",
  tableHead: "bg-slate-950/80 text-xs text-slate-400 border-b border-slate-800",
  tableRow: "divide-y divide-slate-800/80",
} as const;

export const INTEL_CHART = {
  grid: "#1e293b",
  axis: "#94a3b8",
  tooltipStyle: {
    backgroundColor: "#0f172a",
    borderColor: "#1e293b",
    color: "#f8fafc",
    borderRadius: "0.5rem",
    fontSize: "12px",
  },
} as const;
