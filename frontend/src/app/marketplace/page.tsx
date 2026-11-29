"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Search, Tag, ArrowRight } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { getCategories, getProducts, recordCustomerEvent } from "@/lib/api";

export default function MarketplacePage() {
  const [products, setProducts] = useState<any[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [query, setQuery] = useState("");
  const [selectedCat, setSelectedCat] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load(q?: string, cat?: string) {
    setLoading(true);
    setError(null);
    try {
      const [prods, cats] = await Promise.all([
        getProducts({ q: q || undefined, category: cat || undefined }),
        categories.length ? Promise.resolve(categories) : getCategories(),
      ]);
      setProducts(prods);
      if (!categories.length) setCategories(cats);
    } catch {
      setError("Failed to load marketplace catalog.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    await load(query, selectedCat);
    // Log search signal for the first matched product if query is non-empty
    if (query.trim() && products.length > 0) {
      recordCustomerEvent({
        product_id: products[0].id,
        session_id: "web_customer_session",
        event_type: "search",
      }).catch(() => {});
    }
  }

  return (
    <AppShell
      title="Customer Marketplace"
      subtitle="Discover local products, check nearby store stock, and request restocks"
    >
      <form
        onSubmit={handleSearch}
        className="bg-white p-4 rounded-xl border border-slate-200 flex flex-wrap gap-3 items-center"
      >
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search products by name or SKU..."
            className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-sm"
          />
        </div>
        <select
          value={selectedCat}
          onChange={(e) => {
            setSelectedCat(e.target.value);
            load(query, e.target.value);
          }}
          className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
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
          className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium"
        >
          Search
        </button>
      </form>

      {error && (
        <div className="p-4 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3, 4, 5, 6].map((n) => (
            <div key={n} className="h-36 rounded-xl bg-slate-200 animate-pulse" />
          ))}
        </div>
      ) : products.length === 0 ? (
        <div className="p-10 text-center bg-white rounded-xl border border-slate-200 text-sm text-slate-500">
          No products matched your search.
        </div>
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
