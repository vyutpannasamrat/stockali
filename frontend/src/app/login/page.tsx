"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { BarChart3 } from "lucide-react";
import { login, register } from "@/lib/api";
import { SyntheticBadge } from "@/components/synthetic-badge";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<"customer" | "retailer" | "admin">("retailer");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      if (mode === "register") {
        await register(username, password, role);
      }
      const res = await login(username, password);
      localStorage.setItem("stockali_token", res.access_token);
      localStorage.setItem("stockali_username", res.username);
      localStorage.setItem("stockali_role", res.role);
      if (res.role === "customer") router.push("/marketplace");
      else if (res.role === "admin") router.push("/admin");
      else router.push("/dashboard");
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Authentication failed");
    } finally {
      setLoading(false);
    }
  }

  function fillDemo(u: string) {
    setMode("login");
    setUsername(u);
    setPassword("stockali123");
    setError(null);
  }

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-6">
      <div className="max-w-md w-full bg-white rounded-xl border border-slate-200 shadow-sm p-7 space-y-6">
        <div className="flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2 font-bold text-slate-900">
            <BarChart3 className="w-5 h-5 text-blue-600" />
            STOCKALI
          </Link>
          <SyntheticBadge />
        </div>

        <div className="flex border-b border-slate-200 text-sm">
          <button
            type="button"
            onClick={() => setMode("login")}
            className={`pb-2.5 px-4 font-medium border-b-2 ${
              mode === "login"
                ? "border-blue-600 text-blue-600"
                : "border-transparent text-slate-500"
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => setMode("register")}
            className={`pb-2.5 px-4 font-medium border-b-2 ${
              mode === "register"
                ? "border-blue-600 text-blue-600"
                : "border-transparent text-slate-500"
            }`}
          >
            Create Account
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Username</label>
            <input
              type="text"
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              placeholder="e.g. retailer1"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              placeholder="••••••••"
            />
          </div>
          {mode === "register" && (
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Role</label>
              <select
                value={role}
                onChange={(e) => setRole(e.target.value as any)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
              >
                <option value="customer">Customer</option>
                <option value="retailer">Retailer</option>
                <option value="admin">Administrator</option>
              </select>
            </div>
          )}

          {error && (
            <div className="p-2.5 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium disabled:opacity-50"
          >
            {loading ? "Please wait..." : mode === "login" ? "Sign In" : "Register & Sign In"}
          </button>
        </form>

        <div className="pt-3 border-t border-slate-100 space-y-2">
          <div className="text-xs text-slate-500 font-medium">Quick-fill demo accounts:</div>
          <div className="grid grid-cols-3 gap-2">
            {["customer1", "retailer1", "admin1"].map((u) => (
              <button
                key={u}
                type="button"
                onClick={() => fillDemo(u)}
                className="px-2 py-1.5 rounded border border-slate-200 hover:bg-slate-50 text-xs font-mono text-slate-700"
              >
                {u}
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
