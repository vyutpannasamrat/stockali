"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BarChart3,
  Boxes,
  ClipboardList,
  Compass,
  Cpu,
  FlaskConical,
  LayoutDashboard,
  LogIn,
  LogOut,
  MapPin,
  Menu,
  Network,
  Package,
  ShieldCheck,
  ShoppingBag,
  Store,
  TrendingUp,
  UserCheck,
  X,
} from "lucide-react";
import { SyntheticBadge } from "@/components/synthetic-badge";

const NAV_ITEMS = [
  { href: "/marketplace", label: "Marketplace", icon: ShoppingBag, group: "Customer" },
  { href: "/map", label: "Nearby Stores", icon: MapPin, group: "Customer" },
  { href: "/shopping-lists", label: "Shopping & Pickups", icon: ClipboardList, group: "Customer" },
  { href: "/account", label: "Account & Alerts", icon: UserCheck, group: "Customer" },
  { href: "/dashboard", label: "Retailer Dashboard", icon: LayoutDashboard, group: "Retailer" },
  { href: "/retailer/operations", label: "Store Operations", icon: Store, group: "Retailer" },
  { href: "/inventory", label: "Inventory", icon: Boxes, group: "Retailer" },
  { href: "/products", label: "Products", icon: Package, group: "Retailer" },
  { href: "/dashboard/command-center", label: "Command Center", icon: Cpu, group: "Intelligence" },
  { href: "/signals", label: "Demand Signals", icon: Activity, group: "Intelligence" },
  { href: "/forecasts", label: "Forecasting", icon: TrendingUp, group: "Intelligence" },
  { href: "/replenishment", label: "Replenishment", icon: Compass, group: "Intelligence" },
  { href: "/research", label: "F2 vs F0+ Research", icon: FlaskConical, group: "Intelligence" },
  { href: "/dashboard/graph-explorer", label: "Graph Explorer", icon: Network, group: "Intelligence" },
  { href: "/admin", label: "Admin & Quality", icon: ShieldCheck, group: "Admin" },
];

export function AppShell({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<{ username: string; role: string } | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const uname = localStorage.getItem("stockali_username");
    const role = localStorage.getItem("stockali_role");
    if (uname && role) {
      setUser({ username: uname, role });
    }
  }, []);

  function handleLogout() {
    localStorage.removeItem("stockali_token");
    localStorage.removeItem("stockali_username");
    localStorage.removeItem("stockali_role");
    setUser(null);
    router.push("/login");
  }

  return (
    <div className="min-h-screen bg-slate-50 flex">
      {/* Mobile overlay */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-slate-900/50 md:hidden"
          onClick={() => setMobileOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Sidebar */}
      <aside
        aria-label="Primary navigation"
        className={`fixed inset-y-0 left-0 z-50 w-64 bg-slate-900 text-slate-100 flex flex-col shrink-0 transition-transform duration-200 md:static md:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="px-5 py-5 border-b border-slate-800 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5">
            <BarChart3 className="w-6 h-6 text-blue-400" />
            <div>
              <div className="font-bold tracking-tight text-white">STOCKALI</div>
              <div className="text-[11px] text-slate-400">Demand-Aware Retail</div>
            </div>
          </Link>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation menu"
            className="md:hidden p-1.5 rounded text-slate-300 hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href || pathname.startsWith(item.href + "/");
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 px-3 py-2 rounded-md text-sm transition-colors ${
                  active
                    ? "bg-blue-600 text-white font-medium"
                    : "text-slate-300 hover:bg-slate-800 hover:text-white"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-800 space-y-3">
          {user ? (
            <div className="flex items-center justify-between text-xs">
              <div>
                <div className="font-medium text-white">{user.username}</div>
                <div className="text-slate-400 uppercase tracking-wider text-[10px]">
                  {user.role}
                </div>
              </div>
              <button
                onClick={handleLogout}
                className="p-1.5 rounded hover:bg-slate-800 text-slate-300"
                title="Sign out"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          ) : (
            <Link
              href="/login"
              className="flex items-center justify-center gap-2 w-full py-2 px-3 rounded-md bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium"
            >
              <LogIn className="w-3.5 h-3.5" />
              Sign In
            </Link>
          )}
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-white border-b border-slate-200 px-4 sm:px-6 py-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              className="md:hidden p-2 rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="min-w-0">
              <h1 className="text-lg sm:text-xl font-bold text-slate-900 truncate">{title}</h1>
              {subtitle && <p className="text-xs sm:text-sm text-slate-500">{subtitle}</p>}
            </div>
          </div>
          <SyntheticBadge />
        </header>

        <main className="flex-1 p-4 sm:p-6 space-y-6 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
