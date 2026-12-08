"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { BarChart3, Eye, EyeOff } from "lucide-react";
import { login, register } from "@/lib/api";
import { SyntheticBadge } from "@/components/synthetic-badge";

const DEMO_PASSWORD = process.env.NEXT_PUBLIC_DEMO_PASSWORD || "stockali123";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [role, setRole] = useState<"customer" | "retailer">("customer");
  const [businessName, setBusinessName] = useState("");
  const [businessCategory, setBusinessCategory] = useState("Groceries & Kirana");
  const [gstNumber, setGstNumber] = useState("");
  const [contactPhone, setContactPhone] = useState("");
  const [city, setCity] = useState("Bengaluru");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    if (mode === "register") {
      if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
        setError("Password must be at least 8 characters and include a letter and a digit.");
        return;
      }
    }
    setLoading(true);
    try {
      if (mode === "register") {
        const reg = await register(
          username,
          password,
          role,
          role === "retailer"
            ? {
                business_name: businessName.trim() || undefined,
                business_category: businessCategory.trim() || undefined,
                gst_number: gstNumber.trim() || undefined,
                contact_phone: contactPhone.trim() || undefined,
                city: city.trim() || undefined,
              }
            : undefined
        );
        if (reg?.retailer_status === "pending") {
          setNotice("Retailer application submitted (pending Admin approval). Signed in with customer access until approved.");
        }
      }
      const res = await login(username, password);
      localStorage.setItem("stockali_token", res.access_token);
      localStorage.setItem("stockali_username", res.username);
      localStorage.setItem("stockali_role", res.role);
      if (res.role === "customer") router.push("/marketplace");
      else if (res.role === "admin") router.push("/admin");
      else router.push("/dashboard");
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setError(typeof detail === "string" ? detail : "Authentication failed");
    } finally {
      setLoading(false);
    }
  }

  function fillDemo(u: string) {
    setMode("login");
    setUsername(u);
    setPassword(DEMO_PASSWORD);
    setNotice(null);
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
            <label htmlFor="login-username" className="block text-xs font-medium text-slate-700 mb-1">Username</label>
            <input
              id="login-username"
              type="text"
              autoComplete="username"
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              placeholder="e.g. retailer1"
            />
          </div>
          <div>
            <label htmlFor="login-password" className="block text-xs font-medium text-slate-700 mb-1">Password</label>
            <div className="relative">
              <input
                id="login-password"
                type={showPassword ? "text" : "password"}
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full px-3 py-2 pr-10 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                placeholder="••••••••"
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? "Hide password" : "Show password"}
                aria-pressed={showPassword}
                className="absolute inset-y-0 right-0 px-2.5 flex items-center text-slate-500 hover:text-slate-700"
              >
                {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
          </div>
          {mode === "register" && (
            <div className="space-y-3">
              <div>
                <label htmlFor="login-role" className="block text-xs font-medium text-slate-700 mb-1">Role</label>
                <select
                  id="login-role"
                  value={role}
                  onChange={(e) => setRole(e.target.value as "customer" | "retailer")}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
                >
                  <option value="customer">Customer</option>
                  <option value="retailer">Retailer (Business Account)</option>
                </select>
              </div>
              {role === "retailer" && (
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 space-y-2.5">
                  <div className="text-xs font-semibold text-slate-800">Business Onboarding Details</div>
                  <div>
                    <label htmlFor="reg-biz-name" className="block text-[11px] font-medium text-slate-600 mb-0.5">Business / Legal Name</label>
                    <input
                      id="reg-biz-name"
                      type="text"
                      value={businessName}
                      onChange={(e) => setBusinessName(e.target.value)}
                      placeholder="e.g. Phagwara Fresh Mart"
                      className="w-full px-2.5 py-1.5 rounded border border-slate-300 text-xs"
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label htmlFor="reg-biz-cat" className="block text-[11px] font-medium text-slate-600 mb-0.5">Category</label>
                      <input
                        id="reg-biz-cat"
                        type="text"
                        value={businessCategory}
                        onChange={(e) => setBusinessCategory(e.target.value)}
                        className="w-full px-2.5 py-1.5 rounded border border-slate-300 text-xs"
                      />
                    </div>
                    <div>
                      <label htmlFor="reg-biz-city" className="block text-[11px] font-medium text-slate-600 mb-0.5">City</label>
                      <input
                        id="reg-biz-city"
                        type="text"
                        value={city}
                        onChange={(e) => setCity(e.target.value)}
                        className="w-full px-2.5 py-1.5 rounded border border-slate-300 text-xs"
                      />
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label htmlFor="reg-biz-gst" className="block text-[11px] font-medium text-slate-600 mb-0.5">GST / Reg No.</label>
                      <input
                        id="reg-biz-gst"
                        type="text"
                        value={gstNumber}
                        onChange={(e) => setGstNumber(e.target.value)}
                        placeholder="Optional"
                        className="w-full px-2.5 py-1.5 rounded border border-slate-300 text-xs"
                      />
                    </div>
                    <div>
                      <label htmlFor="reg-biz-phone" className="block text-[11px] font-medium text-slate-600 mb-0.5">Contact Phone</label>
                      <input
                        id="reg-biz-phone"
                        type="text"
                        value={contactPhone}
                        onChange={(e) => setContactPhone(e.target.value)}
                        placeholder="+91-..."
                        className="w-full px-2.5 py-1.5 rounded border border-slate-300 text-xs"
                      />
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {notice && (
            <div className="p-2.5 rounded-lg bg-blue-50 border border-blue-200 text-xs text-blue-800">
              {notice}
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
