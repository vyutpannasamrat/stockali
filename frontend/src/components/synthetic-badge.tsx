"use client";

export function SyntheticBadge({
  label = "SYNTHETIC DATA",
  dark = false,
}: {
  label?: string;
  dark?: boolean;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border ${
        dark
          ? "bg-amber-950/70 text-amber-200 border-amber-500/40"
          : "bg-amber-100 text-amber-900 border-amber-300"
      }`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${dark ? "bg-amber-400" : "bg-amber-500"}`} />
      {label}
    </span>
  );
}

export function ResearchDisclaimer({ dark = false }: { dark?: boolean }) {
  return (
    <div
      className={`rounded-lg border px-4 py-3 text-xs ${
        dark
          ? "border-amber-500/30 bg-amber-950/40 text-amber-200"
          : "border-amber-200 bg-amber-50/80 text-amber-950"
      }`}
    >
      <strong>Research Integrity Notice:</strong> These forecasting results are based on
      synthetically generated data with controlled seasonal patterns. They demonstrate the
      pipeline&apos;s methodology and do not constitute evidence of real-world demand forecasting
      performance or business value.
    </div>
  );
}
