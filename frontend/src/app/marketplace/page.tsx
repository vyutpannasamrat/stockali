"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { MapPin, Search, ArrowRight, ClipboardList, LayoutGrid, List, Scale, X } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { EmptyState, ErrorBanner } from "@/components/ui/FeedbackStates";
import { ProductCard } from "@/components/ui/product-card";
import { getCategories, getProducts, recordCustomerEvent } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

const CATEGORY_IMAGES: Record<string, string> = {
  groceries: "https://images.unsplash.com/photo-1542838132-92c53300491e?auto=format&fit=crop&w=640&q=80",
  dairy: "https://images.unsplash.com/photo-1628088062854-d1870b4553da?auto=format&fit=crop&w=640&q=80",
  beverages: "https://images.unsplash.com/photo-1513558161293-cdaf765ed2fd?auto=format&fit=crop&w=640&q=80",
  snacks: "https://images.unsplash.com/photo-1621939514649-280e2ee25f60?auto=format&fit=crop&w=640&q=80",
  bakery: "https://images.unsplash.com/photo-1509440159596-0249088772ff?auto=format&fit=crop&w=640&q=80",
  household: "https://images.unsplash.com/photo-1583947215259-38e31be8751f?auto=format&fit=crop&w=640&q=80",
  "personal care": "https://images.unsplash.com/photo-1556228720-195a672e8a03?auto=format&fit=crop&w=640&q=80",
  electronics: "https://images.unsplash.com/photo-1498049794561-7780e7231661?auto=format&fit=crop&w=640&q=80",
  stationery: "https://images.unsplash.com/photo-1456735190827-d1262f71b8a3?auto=format&fit=crop&w=640&q=80",
};

function getCategoryImage(category?: string): string {
  const key = (category ?? "").toLowerCase();
  for (const [k, url] of Object.entries(CATEGORY_IMAGES)) {
    if (key.includes(k)) return url;
  }
  return "https://images.unsplash.com/photo-1604719312566-8912e9227c6a?auto=format&fit=crop&w=640&q=80";
}

export default function MarketplacePage() {
  const { t } = useI18n();
  const [products, setProducts] = useState<any[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [query, setQuery] = useState("");
  const [selectedCat, setSelectedCat] = useState("");
  const [layoutMode, setLayoutMode] = useState<"grid" | "list">("grid");
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load(q?: string, cat?: string): Promise<any[]> {
    setLoading(true);
    setError(null);
    try {
      const [prods, cats] = await Promise.all([
        getProducts({ q: q || undefined, category: cat || undefined }),
        categories.length ? Promise.resolve(categories) : getCategories(),
      ]);
      setProducts(prods);
      if (!categories.length) setCategories(cats);
      return prods;
    } catch {
      setError("Failed to load marketplace catalog.");
      return [];
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    const prods = await load(query, selectedCat);
    if (query.trim() && prods.length > 0) {
      recordCustomerEvent({
        product_id: prods[0].id,
        session_id: "web_customer_session",
        event_type: "search",
      }).catch(() => {});
    }
  }

  return (
    <AppShell
      title={t("customer.marketplaceTitle")}
      subtitle={t("customer.marketplaceSubtitle")}
    >
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <Link
          href="/map"
          className="min-h-[48px] flex items-center justify-between p-4 rounded-xl bg-blue-50 border border-blue-200 hover:bg-blue-100 transition"
        >
          <span className="flex items-center gap-2.5 text-sm font-semibold text-blue-900">
            <MapPin className="w-5 h-5 text-blue-600" />
            {t("customer.nearbyStores")} (2–25 km)
          </span>
          <ArrowRight className="w-4 h-4 text-blue-700" />
        </Link>
        <Link
          href="/shopping-lists"
          className="min-h-[48px] flex items-center justify-between p-4 rounded-xl bg-emerald-50 border border-emerald-200 hover:bg-emerald-100 transition"
        >
          <span className="flex items-center gap-2.5 text-sm font-semibold text-emerald-900">
            <ClipboardList className="w-5 h-5 text-emerald-600" />
            {t("nav.shoppingList")} & {t("nav.orders")}
          </span>
          <ArrowRight className="w-4 h-4 text-emerald-700" />
        </Link>
      </div>

      <form
        onSubmit={handleSearch}
        className="bg-white p-4 rounded-xl border border-slate-200 flex flex-wrap gap-3 items-center"
      >
        <div className="relative flex-1 min-w-[220px]">
          <label htmlFor="marketplace-search" className="sr-only">
            {t("customer.searchPlaceholder")}
          </label>
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3.5" />
          <input
            id="marketplace-search"
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t("customer.searchPlaceholder")}
            className="w-full min-h-[44px] pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-sm"
          />
        </div>
        <label htmlFor="marketplace-category" className="sr-only">
          Category
        </label>
        <select
          id="marketplace-category"
          value={selectedCat}
          onChange={(e) => {
            setSelectedCat(e.target.value);
            load(query, e.target.value);
          }}
          className="min-h-[44px] px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
        >
          <option value="">{t("ui.allCategories")}</option>
          {categories.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        <button
          type="submit"
          className="min-h-[44px] px-5 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-semibold"
        >
          {t("customer.searchBtn")}
        </button>
        <div className="inline-flex rounded-lg border border-slate-300 bg-slate-50 p-0.5">
          <button
            type="button"
            onClick={() => setLayoutMode("grid")}
            aria-label="Grid view"
            className={`min-h-[38px] px-2.5 rounded-md inline-flex items-center gap-1 text-xs font-medium transition ${
              layoutMode === "grid" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600 hover:text-slate-900"
            }`}
          >
            <LayoutGrid className="w-3.5 h-3.5" />
            Grid
          </button>
          <button
            type="button"
            onClick={() => setLayoutMode("list")}
            aria-label="List view"
            className={`min-h-[38px] px-2.5 rounded-md inline-flex items-center gap-1 text-xs font-medium transition ${
              layoutMode === "list" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600 hover:text-slate-900"
            }`}
          >
            <List className="w-3.5 h-3.5" />
            List
          </button>
        </div>
      </form>

      {compareIds.length > 0 && (
        <div className="bg-slate-900 text-white px-4 py-3 rounded-xl flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2 flex-wrap">
            <Scale className="w-4 h-4 text-blue-400 shrink-0" />
            <span className="font-semibold">
              Comparing {compareIds.length} product{compareIds.length > 1 ? "s" : ""}:
            </span>
            {products
              .filter((p) => compareIds.includes(p.id))
              .map((p) => (
                <span
                  key={p.id}
                  className="inline-flex items-center gap-1.5 bg-slate-800 px-2.5 py-1 rounded-md"
                >
                  <span>{p.name}</span>
                  <span className="text-blue-300 font-semibold">
                    ₹{Number(p.unit_price).toFixed(2)}
                  </span>
                  <button
                    type="button"
                    aria-label={`Remove ${p.name} from compare`}
                    onClick={() => setCompareIds((prev) => prev.filter((id) => id !== p.id))}
                    className="text-slate-400 hover:text-white"
                  >
                    <X className="w-3 h-3" />
                  </button>
                </span>
              ))}
          </div>
          <button
            type="button"
            onClick={() => setCompareIds([])}
            className="text-slate-300 hover:text-white underline underline-offset-2"
          >
            Clear
          </button>
        </div>
      )}

      {error && (
        <ErrorBanner message={error} onRetry={() => load(query, selectedCat)} />
      )}

      {loading ? (
        <div className={layoutMode === "grid" ? "grid sm:grid-cols-2 lg:grid-cols-3 gap-4" : "flex flex-col gap-3"}>
          {[1, 2, 3, 4, 5, 6].map((n) => (
            <ProductCard key={n} loading layout={layoutMode} />
          ))}
        </div>
      ) : products.length === 0 ? (
        <EmptyState
          title={t("customer.noProducts")}
          description={t("customer.noProductsDesc")}
          action={
            <button
              type="button"
              onClick={() => {
                setQuery("");
                setSelectedCat("");
                load("", "");
              }}
              className="min-h-[44px] px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium"
            >
              {t("customer.showAllProducts")}
            </button>
          }
        />
      ) : (
        <div className={layoutMode === "grid" ? "grid sm:grid-cols-2 lg:grid-cols-3 gap-4" : "flex flex-col gap-3"}>
          {products.map((p) => (
            <ProductCard
              key={p.id}
              layout={layoutMode}
              title={p.name}
              description={p.description}
              merchant={p.sku}
              badge={p.category}
              href={`/products/${p.id}`}
              image={getCategoryImage(p.category)}
              imageAlt={p.name}
              price={Number(p.unit_price)}
              currency="INR"
              locale="en-IN"
              shipping={
                p.demand_pattern
                  ? `Demand: ${p.demand_pattern} [SYNTHETIC]`
                  : "Local pickup catalog [SYNTHETIC]"
              }
              comparable
              compared={compareIds.includes(p.id)}
              onComparedChange={(checked) =>
                setCompareIds((prev) =>
                  checked
                    ? prev.includes(p.id)
                      ? prev
                      : [...prev, p.id]
                    : prev.filter((id) => id !== p.id),
                )
              }
              footerSlot={
                <Link
                  href={`/products/${p.id}`}
                  className="inline-flex w-full min-h-[38px] items-center justify-center gap-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold px-3 py-2 transition"
                >
                  Check Availability <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              }
            />
          ))}
        </div>
      )}
    </AppShell>
  );
}
