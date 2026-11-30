"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { MapPin, Search, Tag, ArrowRight, ClipboardList } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { EmptyState, ErrorBanner } from "@/components/ui/FeedbackStates";
import { getCategories, getProducts, recordCustomerEvent } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export default function MarketplacePage() {
  const { t } = useI18n();
  const [products, setProducts] = useState<any[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [query, setQuery] = useState("");
  const [selectedCat, setSelectedCat] = useState("");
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
      title="Local Marketplace"
      subtitle="Search everyday products, compare nearby store prices, and reserve for pickup"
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
          <option value="">All Categories</option>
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
      </form>

      {error && (
        <ErrorBanner message={error} onRetry={() => load(query, selectedCat)} />
      )}

      {loading ? (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3, 4, 5, 6].map((n) => (
            <div key={n} className="h-36 rounded-xl bg-slate-200 animate-pulse" />
          ))}
        </div>
      ) : products.length === 0 ? (
        <EmptyState
          title="No products found"
          description="Try a different search word or select All Categories."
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
              Show All Products
            </button>
          }
        />
      ) : (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {products.map((p) => (
            <Link
              key={p.id}
              href={`/products/${p.id}`}
              className="bg-white p-5 rounded-xl border border-slate-200 hover:border-blue-400 transition flex flex-col justify-between gap-3"
            >
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-xs text-slate-500">
                  <span className="inline-flex items-center gap-1 font-medium text-blue-700 bg-blue-50 px-2 py-0.5 rounded">
                    <Tag className="w-3 h-3" /> {p.category}
                  </span>
                  <span className="font-mono">{p.sku}</span>
                </div>
                <h3 className="font-semibold text-slate-900">{p.name}</h3>
                <p className="text-xs text-slate-500 line-clamp-2">{p.description}</p>
              </div>
              <div className="flex items-center justify-between pt-2 border-t border-slate-100">
                <span className="font-bold text-slate-900">₹{Number(p.unit_price).toFixed(2)}</span>
                <span className="inline-flex items-center gap-1 text-xs font-medium text-blue-600">
                  Check Availability <ArrowRight className="w-3.5 h-3.5" />
                </span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </AppShell>
  );
}
