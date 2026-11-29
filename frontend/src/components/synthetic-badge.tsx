"use client";

export function SyntheticBadge({ label = "SYNTHETIC DATA" }: { label?: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-900 text-xs font-medium border border-amber-300">
      <span className="w-1.5 h-1.5 rounded-full bg-amber-500" />
      {label}
    </span>
  );
}

export function ResearchDisclaimer() {
  return (
    <div className="rounded-lg border border-amber-200 bg-amber-50/80 px-4 py-3 text-xs text-amber-950">
      <strong>Research Integrity Notice:</strong> These forecasting results are based on
      synthetically generated data with controlled seasonal patterns. They demonstrate the
      pipeline&apos;s methodology and do not constitute evidence of real-world demand forecasting
      performance or business value.
    </div>
  );
}
