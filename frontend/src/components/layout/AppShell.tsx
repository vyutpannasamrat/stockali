"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import {
  Activity,
  BarChart3,
  Boxes,
  ChevronDown,
  ChevronRight,
  ClipboardList,
  Compass,
  Cpu,
  FlaskConical,
  Globe,
  Home,
  LayoutDashboard,
  LogIn,
  LogOut,
  MapPin,
  Menu,
  Network,
  PackageCheck,
  Settings,
  ShieldCheck,
  ShoppingBag,
  SlidersHorizontal,
  TrendingUp,
  UserCheck,
  X,
} from "lucide-react";
import { SyntheticBadge } from "@/components/synthetic-badge";
import { LANGUAGE_OPTIONS, SupportedLang, useI18n } from "@/lib/i18n";
import { isIntelligenceRoute } from "@/lib/theme";

export function useSimpleMode(): [boolean, (val: boolean) => void] {
  const [simple, setSimpleState] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") return;
    setSimpleState(localStorage.getItem("stockali_simple_mode") === "true");
    const handler = () => {
      setSimpleState(localStorage.getItem("stockali_simple_mode") === "true");
    };
    window.addEventListener("stockali:simple-mode-changed", handler);
    return () => window.removeEventListener("stockali:simple-mode-changed", handler);
  }, []);

  function setSimple(val: boolean) {
    setSimpleState(val);
    if (typeof window !== "undefined") {
      localStorage.setItem("stockali_simple_mode", val ? "true" : "false");
      window.dispatchEvent(new CustomEvent("stockali:simple-mode-changed"));
    }
  }

  return [simple, setSimple];
}

interface NavItem {
  href: string;
  labelKey?: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

function isNavHrefActive(href: string, pathname: string, currentTab: string | null): boolean {
  const [baseHref, queryPart] = href.split("?");
  const itemTab = queryPart ? new URLSearchParams(queryPart).get("tab") : null;
  if (itemTab) {
    return pathname === baseHref && currentTab === itemTab;
  }
  if (baseHref === "/shopping-lists") {
    return pathname === baseHref && currentTab !== "orders";
  }
  if (baseHref === "/retailer/operations") {
    return pathname === baseHref && !currentTab;
  }
  if (baseHref === "/dashboard" || baseHref === "/admin") {
    return pathname === baseHref;
  }
  return pathname === baseHref || (baseHref !== "/" && pathname.startsWith(baseHref + "/"));
}

function NavItemLink({
  item,
  pathname,
  simpleMode,
  displayLabel,
  onClick,
}: {
  item: NavItem;
  pathname: string;
  simpleMode: boolean;
  displayLabel: string;
  onClick: () => void;
}) {
  const searchParams = useSearchParams();
  const Icon = item.icon;
  const active = isNavHrefActive(item.href, pathname, searchParams.get("tab"));

  return (
    <Link
      href={item.href}
      onClick={onClick}
      className={`flex items-center gap-3 px-3 ${simpleMode ? "py-3.5 text-base" : "py-2.5 text-sm"} min-h-[44px] rounded-lg transition-colors ${
        active ? "bg-blue-600 text-white font-medium" : "text-slate-200 hover:bg-slate-800 hover:text-white"
      }`}
    >
      <Icon className={`${simpleMode ? "w-5 h-5" : "w-4 h-4"} shrink-0`} />
      <span>{displayLabel}</span>
    </Link>
  );
}

function MobileNavItemLink({
  item,
  pathname,
  displayLabel,
}: {
  item: NavItem;
  pathname: string;
  displayLabel: string;
}) {
  const searchParams = useSearchParams();
  const Icon = item.icon;
  const active = isNavHrefActive(item.href, pathname, searchParams.get("tab"));

  return (
    <Link
      href={item.href}
      className={`flex flex-col items-center justify-center py-2 min-h-[56px] text-[11px] font-medium ${
        active ? "text-blue-600" : "text-slate-600 hover:text-slate-900"
      }`}
    >
      <Icon className="w-5 h-5 mb-0.5" />
      <span className="truncate max-w-full px-1">{displayLabel}</span>
    </Link>
  );
}

const CUSTOMER_NAV: NavItem[] = [
  { href: "/marketplace", labelKey: "nav.home", label: "Home", icon: Home },
  { href: "/map", labelKey: "nav.explore", label: "Explore", icon: MapPin },
  { href: "/shopping-lists", labelKey: "nav.shoppingList", label: "Shopping List", icon: ClipboardList },
  { href: "/shopping-lists?tab=orders", labelKey: "nav.orders", label: "Orders", icon: PackageCheck },
  { href: "/account", labelKey: "nav.profile", label: "Profile", icon: UserCheck },
];

const RETAILER_NAV: NavItem[] = [
  { href: "/dashboard", labelKey: "nav.overview", label: "Overview", icon: LayoutDashboard },
  { href: "/dashboard/sales-analytics", label: "Sales Analytics", icon: BarChart3 },
  { href: "/retailer/operations?tab=pickups", labelKey: "nav.orders", label: "Orders", icon: PackageCheck },
  { href: "/inventory", labelKey: "nav.inventory", label: "Inventory", icon: Boxes },
  { href: "/retailer/operations?tab=movements", labelKey: "nav.sales", label: "Sales", icon: ShoppingBag },
  { href: "/replenishment", labelKey: "nav.restocking", label: "Restocking", icon: Compass },
  { href: "/retailer/operations?tab=verification", labelKey: "nav.settings", label: "Settings", icon: Settings },
];

const INTELLIGENCE_NAV: NavItem[] = [
  { href: "/forecasts", labelKey: "nav.forecasting", label: "Forecasting", icon: TrendingUp },
  { href: "/signals", labelKey: "nav.demandSignals", label: "Demand Signals", icon: Activity },
  { href: "/research", labelKey: "nav.research", label: "F2 vs F0+ Research", icon: FlaskConical },
  { href: "/dashboard/command-center", labelKey: "nav.commandCenter", label: "Command Center", icon: Cpu },
  { href: "/dashboard/graph-explorer", labelKey: "nav.graphExplorer", label: "Graph Explorer", icon: Network },
];

const ADMIN_NAV: NavItem[] = [
  { href: "/admin", labelKey: "nav.admin", label: "Admin & Quality", icon: ShieldCheck },
  { href: "/admin/workspace", label: "Ops Workspace", icon: LayoutDashboard },
];

export function AppShell({
  title,
  subtitle,
  theme,
  children,
}: {
  title: string;
  subtitle?: string;
  theme?: "operational" | "intelligence";
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { lang, setLang, t } = useI18n();
  const [simpleMode, setSimpleMode] = useSimpleMode();
  const [user, setUser] = useState<{ username: string; role: string } | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const isIntelligence =
    theme === "intelligence" || (theme !== "operational" && isIntelligenceRoute(pathname));
  const [showAdvanced, setShowAdvanced] = useState(isIntelligence);
  const [sessionExpired, setSessionExpired] = useState(false);

  useEffect(() => {
    if (simpleMode && !isIntelligence) {
      setShowAdvanced(false);
    }
  }, [simpleMode, isIntelligence]);

  useEffect(() => {
    const uname = localStorage.getItem("stockali_username");
    const role = localStorage.getItem("stockali_role");
    if (uname && role) {
      setUser({ username: uname, role });
    }
    const onExpired = () => {
      setUser(null);
      setSessionExpired(true);
    };
    window.addEventListener("stockali:session-expired", onExpired);
    return () => window.removeEventListener("stockali:session-expired", onExpired);
  }, []);

  function handleLogout() {
    localStorage.removeItem("stockali_token");
    localStorage.removeItem("stockali_username");
    localStorage.removeItem("stockali_role");
    setUser(null);
    router.push("/login");
  }

  const effectiveRole = user?.role || "customer";
  const isCustomerView = effectiveRole === "customer";
  const isRetailerView = effectiveRole === "retailer";
  const isAdminView = effectiveRole === "admin";

  const primaryItems = isAdminView
    ? ADMIN_NAV
    : isRetailerView
    ? RETAILER_NAV
    : CUSTOMER_NAV;

  return (
    <div
      data-theme={isIntelligence ? "intelligence" : "operational"}
      className={`min-h-screen flex ${
        isIntelligence ? "bg-slate-950 text-slate-100" : "bg-slate-50 text-slate-900"
      } ${simpleMode && isRetailerView ? "text-base" : ""}`}
    >
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:px-4 focus:py-2 focus:rounded-lg focus:bg-blue-600 focus:text-white focus:text-sm focus:font-semibold"
      >
        {t("app.skipToMain")}
      </a>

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
        className={`fixed inset-y-0 left-0 z-50 w-64 ${
          isIntelligence ? "bg-slate-950 border-r border-slate-800" : "bg-slate-900"
        } text-slate-100 flex flex-col shrink-0 transition-transform duration-200 md:static md:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="px-5 py-5 border-b border-slate-800 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5 min-h-[44px]">
            <BarChart3 className="w-6 h-6 text-blue-400" />
            <div>
              <div className="font-bold tracking-tight text-white">STOCKALI</div>
              <div className="text-xs text-slate-400">{t("app.tagline")}</div>
            </div>
          </Link>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation menu"
            className="md:hidden min-h-[44px] min-w-[44px] flex items-center justify-center rounded text-slate-300 hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          <Suspense fallback={null}>
            {primaryItems.map((item) => {
              const displayLabel = item.labelKey ? t(item.labelKey, item.label) : item.label;
              return (
                <NavItemLink
                  key={item.href}
                  item={item}
                  pathname={pathname}
                  simpleMode={simpleMode}
                  displayLabel={displayLabel}
                  onClick={() => setMobileOpen(false)}
                />
              );
            })}
          </Suspense>

          {(isRetailerView || isAdminView) && (
            <div className="pt-3 mt-3 border-t border-slate-800">
              <button
                type="button"
                onClick={() => setShowAdvanced(!showAdvanced)}
                aria-expanded={showAdvanced}
                className="w-full flex items-center justify-between px-3 py-2.5 min-h-[44px] rounded-lg text-xs font-semibold uppercase tracking-wider text-slate-400 hover:bg-slate-800 hover:text-slate-200"
              >
                <span>{t("nav.advancedAnalytics", "Advanced Analytics")}</span>
                {showAdvanced ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
              </button>
              {showAdvanced && (
                <div className="mt-1 space-y-1">
                  {INTELLIGENCE_NAV.map((item) => {
                    const Icon = item.icon;
                    const active = pathname === item.href;
                    return (
                      <Link
                        key={item.href}
                        href={item.href}
                        onClick={() => setMobileOpen(false)}
                        className={`flex items-center gap-3 px-3 py-2 min-h-[44px] rounded-lg text-sm transition-colors ${
                          active
                            ? isIntelligence
                              ? "bg-cyan-500/15 text-cyan-300 border border-cyan-500/30 font-medium"
                              : "bg-blue-600 text-white font-medium"
                            : "text-slate-300 hover:bg-slate-800 hover:text-white"
                        }`}
                      >
                        <Icon className="w-4 h-4 shrink-0" />
                        <span>{item.labelKey ? t(item.labelKey, item.label) : item.label}</span>
                      </Link>
                    );
                  })}
                  {isAdminView &&
                    RETAILER_NAV.map((item) => {
                      const Icon = item.icon;
                      return (
                        <Link
                          key={item.href}
                          href={item.href}
                          onClick={() => setMobileOpen(false)}
                          className="flex items-center gap-3 px-3 py-2 min-h-[44px] rounded-lg text-sm text-slate-300 hover:bg-slate-800 hover:text-white"
                        >
                          <Icon className="w-4 h-4 shrink-0" />
                          <span>Retailer: {item.label}</span>
                        </Link>
                      );
                    })}
                </div>
              )}
            </div>
          )}
        </nav>

        <div className="p-4 border-t border-slate-800 space-y-3">
          {user ? (
            <div className="flex items-center justify-between text-xs">
              <div>
                <div className="font-medium text-white text-sm">{user.username}</div>
                <div className="text-slate-400 uppercase tracking-wider text-[11px]">
                  {user.role}
                </div>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                aria-label={t("auth.signOut")}
                className="min-h-[44px] min-w-[44px] flex items-center justify-center rounded-lg hover:bg-slate-800 text-slate-300"
                title={t("auth.signOut")}
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          ) : (
            <Link
              href="/login"
              className="flex items-center justify-center gap-2 w-full min-h-[44px] py-2 px-3 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium"
            >
              <LogIn className="w-4 h-4" />
              {t("auth.signIn")}
            </Link>
          )}
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header
          className={`px-4 sm:px-6 py-3.5 flex flex-wrap items-center justify-between gap-3 border-b ${
            isIntelligence
              ? "bg-slate-900/95 border-slate-800 text-slate-100"
              : "bg-white border-slate-200 text-slate-900"
          }`}
        >
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              className={`md:hidden min-h-[44px] min-w-[44px] flex items-center justify-center rounded-lg border focus:outline-none focus:ring-2 focus:ring-blue-500 ${
                isIntelligence
                  ? "border-slate-700 text-slate-200 hover:bg-slate-800"
                  : "border-slate-200 text-slate-700 hover:bg-slate-100"
              }`}
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className={`text-lg sm:text-xl font-bold truncate ${isIntelligence ? "text-white" : "text-slate-900"}`}>
                  {title}
                </h1>
                {isIntelligence && (
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase tracking-wider bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
                    {t("app.intelligenceMode")}
                  </span>
                )}
              </div>
              {subtitle && (
                <p className={`text-xs sm:text-sm ${isIntelligence ? "text-slate-400" : "text-slate-600"}`}>
                  {subtitle}
                </p>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {isIntelligence && (
              <Link
                href={isAdminView ? "/admin" : isRetailerView ? "/dashboard" : "/marketplace"}
                className="min-h-[44px] inline-flex items-center px-3 py-1.5 rounded-lg border border-slate-700 bg-slate-950 hover:bg-slate-800 text-xs font-medium text-slate-200"
              >
                {t("app.operationalView")}
              </Link>
            )}
            {isRetailerView && !isIntelligence && (
              <button
                type="button"
                onClick={() => setSimpleMode(!simpleMode)}
                aria-pressed={simpleMode}
                className={`min-h-[44px] inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs sm:text-sm font-medium transition-colors ${
                  simpleMode
                    ? "bg-blue-600 border-blue-600 text-white"
                    : "bg-white border-slate-300 text-slate-700 hover:bg-slate-50"
                }`}
              >
                <SlidersHorizontal className="w-4 h-4" />
                <span>{t("ui.simpleMode")}</span>
              </button>
            )}

            <label className="sr-only" htmlFor="app-language-select">
              Select language
            </label>
            <div
              className={`inline-flex items-center gap-1.5 border rounded-lg px-2.5 min-h-[44px] ${
                isIntelligence
                  ? "border-slate-700 bg-slate-950 text-slate-200"
                  : "border-slate-300 bg-white text-slate-700"
              }`}
            >
              <Globe className={`w-4 h-4 shrink-0 ${isIntelligence ? "text-cyan-400" : "text-slate-500"}`} />
              <select
                id="app-language-select"
                aria-label="Select language"
                value={lang}
                onChange={(e) => setLang(e.target.value as SupportedLang)}
                className={`bg-transparent text-xs sm:text-sm font-medium focus:outline-none py-1.5 ${
                  isIntelligence ? "text-slate-100" : "text-slate-700"
                }`}
              >
                {LANGUAGE_OPTIONS.map((opt) => (
                  <option
                    key={opt.code}
                    value={opt.code}
                    className={isIntelligence ? "bg-slate-900 text-slate-100" : "bg-white text-slate-900"}
                  >
                    {opt.nativeLabel}
                  </option>
                ))}
              </select>
            </div>

            <SyntheticBadge dark={isIntelligence} />
          </div>
        </header>

        {sessionExpired && (
          <div
            role="alert"
            className="mx-4 sm:mx-6 mt-4 p-4 rounded-xl bg-amber-50 border border-amber-300 text-amber-950 flex flex-wrap items-center justify-between gap-3"
          >
            <span className="text-sm font-medium">{t("auth.sessionExpired")}</span>
            <Link
              href="/login"
              className="min-h-[44px] inline-flex items-center px-4 py-2 rounded-lg bg-amber-700 hover:bg-amber-800 text-white text-sm font-semibold"
            >
              {t("auth.signIn")}
            </Link>
          </div>
        )}

        <main
          id="main-content"
          className={`flex-1 p-4 sm:p-6 space-y-6 max-w-7xl w-full mx-auto ${
            isCustomerView ? "pb-24 md:pb-6" : ""
          }`}
        >
          {children}
        </main>
      </div>

      {/* Mobile-first bottom navigation bar for Customers */}
      {isCustomerView && (
        <nav
          aria-label="Customer bottom navigation"
          className="md:hidden fixed bottom-0 inset-x-0 z-40 bg-white border-t border-slate-200 grid grid-cols-5"
        >
          <Suspense fallback={null}>
            {CUSTOMER_NAV.map((item) => {
              const displayLabel = item.labelKey ? t(item.labelKey, item.label) : item.label;
              return (
                <MobileNavItemLink
                  key={item.href}
                  item={item}
                  pathname={pathname}
                  displayLabel={displayLabel}
                />
              );
            })}
          </Suspense>
        </nav>
      )}
    </div>
  );
}
