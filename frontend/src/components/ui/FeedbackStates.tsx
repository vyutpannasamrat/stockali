"use client";

import React from "react";
import Link from "next/link";
import { AlertCircle, Lock, RefreshCw } from "lucide-react";
import { useI18n } from "@/lib/i18n";

export function ErrorBanner({
  message,
  onRetry,
  isForbidden = false,
  dark = false,
}: {
  message: string;
  onRetry?: () => void;
  isForbidden?: boolean;
  dark?: boolean;
}) {
  const { t } = useI18n();
  return (
    <div
      role="alert"
      className={`p-4 rounded-xl border flex flex-wrap items-center justify-between gap-3 ${
        dark
          ? isForbidden
            ? "bg-amber-950/60 border-amber-500/40 text-amber-200"
            : "bg-rose-950/60 border-rose-500/40 text-rose-200"
          : isForbidden
          ? "bg-amber-50 border-amber-200 text-amber-900"
          : "bg-red-50 border-red-200 text-red-900"
      }`}
    >
      <div className="flex items-start gap-2.5 text-sm">
        {isForbidden ? (
          <Lock className={`w-5 h-5 shrink-0 mt-0.5 ${dark ? "text-amber-400" : "text-amber-700"}`} />
        ) : (
          <AlertCircle className={`w-5 h-5 shrink-0 mt-0.5 ${dark ? "text-rose-400" : "text-red-700"}`} />
        )}
        <div>
          <p className="font-medium">{message}</p>
          {isForbidden && (
            <p className={`text-xs mt-1 ${dark ? "text-amber-300/80" : "text-amber-800"}`}>
              {t("auth.permissionHint")}
            </p>
          )}
        </div>
      </div>
      <div className="flex items-center gap-2">
        {isForbidden && (
          <Link
            href="/login"
            className="min-h-[44px] inline-flex items-center px-4 py-2 rounded-lg bg-amber-700 hover:bg-amber-800 text-white text-sm font-medium"
          >
            {t("auth.signIn")}
          </Link>
        )}
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className={`min-h-[44px] inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border text-sm font-medium ${
              dark
                ? "bg-slate-900 border-slate-700 hover:bg-slate-800 text-slate-100"
                : "bg-white border-slate-300 hover:bg-slate-50 text-slate-800"
            }`}
          >
            <RefreshCw className="w-4 h-4" />
            {t("ui.retry")}
          </button>
        )}
      </div>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
  dark = false,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
  dark?: boolean;
}) {
  return (
    <div
      className={`p-8 sm:p-10 text-center rounded-xl border space-y-2 ${
        dark
          ? "bg-slate-900 border-slate-800 text-slate-100"
          : "bg-white border-slate-200 text-slate-900"
      }`}
    >
      <h3 className={`text-base font-semibold ${dark ? "text-white" : "text-slate-900"}`}>{title}</h3>
      <p className={`text-sm max-w-md mx-auto ${dark ? "text-slate-400" : "text-slate-600"}`}>{description}</p>
      {action && <div className="pt-3">{action}</div>}
    </div>
  );
}

export function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  destructive = true,
  onConfirm,
  onCancel,
}: {
  open: boolean;
  title: string;
  message: string;
  confirmLabel?: string;
  cancelLabel?: string;
  destructive?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  if (!open) return null;
  return (
    <div
      className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-dialog-title"
    >
      <div className="bg-white rounded-xl border border-slate-200 shadow-lg max-w-md w-full p-6 space-y-4">
        <h2 id="confirm-dialog-title" className="text-lg font-bold text-slate-900">
          {title}
        </h2>
        <p className="text-sm text-slate-600">{message}</p>
        <div className="flex flex-wrap justify-end gap-3 pt-2">
          <button
            type="button"
            onClick={onCancel}
            className="min-h-[44px] px-4 py-2 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-slate-800 text-sm font-medium"
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            onClick={onConfirm}
            className={`min-h-[44px] px-4 py-2 rounded-lg text-white text-sm font-semibold ${
              destructive
                ? "bg-red-600 hover:bg-red-700"
                : "bg-blue-600 hover:bg-blue-700"
            }`}
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
