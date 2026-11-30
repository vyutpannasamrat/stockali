"use client";

import { useI18n } from "@/lib/i18n";

export function SyntheticBadge({
  label,
  dark = false,
}: {
  label?: string;
  dark?: boolean;
}) {
  const { t } = useI18n();
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border ${
        dark
          ? "bg-amber-950/70 text-amber-200 border-amber-500/40"
          : "bg-amber-100 text-amber-900 border-amber-300"
      }`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${dark ? "bg-amber-400" : "bg-amber-500"}`} />
      {label || t("ui.syntheticBadge")}
    </span>
  );
}

export function ResearchDisclaimer({ dark = false }: { dark?: boolean }) {
  const { t } = useI18n();
  return (
    <div
      className={`rounded-lg border px-4 py-3 text-xs ${
        dark
          ? "border-amber-500/30 bg-amber-950/40 text-amber-200"
          : "border-amber-200 bg-amber-50/80 text-amber-950"
      }`}
    >
      <strong>{t("ui.researchNoticeTitle")}</strong> {t("ui.researchNoticeBody")}
    </div>
  );
}
