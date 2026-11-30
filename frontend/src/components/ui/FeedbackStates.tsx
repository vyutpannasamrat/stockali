"use client";

import React from "react";
import Link from "next/link";
import { AlertCircle, Lock, RefreshCw } from "lucide-react";

export function ErrorBanner({
  message,
  onRetry,
  isForbidden = false,
}: {
  message: string;
  onRetry?: () => void;
  isForbidden?: boolean;
}) {
  return (
    <div
      role="alert"
      className={`p-4 rounded-xl border flex flex-wrap items-center justify-between gap-3 ${
        isForbidden
          ? "bg-amber-50 border-amber-200 text-amber-900"
          : "bg-red-50 border-red-200 text-red-900"
      }`}
    >
      <div className="flex items-start gap-2.5 text-sm">
        {isForbidden ? (
          <Lock className="w-5 h-5 shrink-0 mt-0.5 text-amber-700" />
        ) : (
          <AlertCircle className="w-5 h-5 shrink-0 mt-0.5 text-red-700" />
        )}
        <div>
          <p className="font-medium">{message}</p>
          {isForbidden && (
            <p className="text-xs mt-1 text-amber-800">
              Please sign in with an authorized account to access this section.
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
            Sign In
          </Link>
        )}
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="min-h-[44px] inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-white border border-slate-300 hover:bg-slate-50 text-slate-800 text-sm font-medium"
          >
            <RefreshCw className="w-4 h-4" />
            Try Again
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
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="p-8 sm:p-10 text-center bg-white rounded-xl border border-slate-200 space-y-2">
      <h3 className="text-base font-semibold text-slate-900">{title}</h3>
      <p className="text-sm text-slate-600 max-w-md mx-auto">{description}</p>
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
