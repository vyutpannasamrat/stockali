"use client";

import React, { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { createProduct, getProducts } from "@/lib/api";

export default function ProductsPage() {
  const [products, setProducts] = useState<any[]>([]);
  const [q, setQ] = useState("");
  const [showAdd, setShowAdd] = useState(false);
  const [form, setForm] = useState({
    sku: "",
    name: "",
    category: "Groceries",
    unit_price: 100,
    unit_cost: 60,
    demand_pattern: "regular",
  });
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  async function load() {
    const data = await getProducts({ q: q || undefined });
    setProducts(data);
  }

  useEffect(() => {
    load();
  }, []);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setMsg(null);
    setErr(null);
    try {
      await createProduct(form);
      setMsg(`Created product ${form.name}.`);
      setShowAdd(false);
      await load();
    } catch (e: any) {
      setErr(e?.response?.data?.detail || "Sign in as retailer or admin to add products.");
    }
  }

  return (
    <AppShell title="Product Catalog" subtitle="Manage SKUs, categories, pricing, and demand profiles">
      <div className="flex flex-wrap items-center justify-between gap-3 bg-white p-4 rounded-xl border border-slate-200">
        <div className="flex gap-2 flex-1 min-w-[240px]">
          <input
            type="text"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search SKU or name..."
            className="px-3 py-2 rounded-lg border border-slate-300 text-sm flex-1"
          />
          <button
            onClick={load}
            className="px-4 py-2 rounded-lg bg-slate-900 text-white text-sm font-medium"
          >
            Search
          </button>
        </div>
        <button
          onClick={() => setShowAdd(!showAdd)}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium"
        >
          <Plus className="w-4 h-4" /> Add Product
        </button>
      </div>

      {msg && <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800">{msg}</div>}
      {err && <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">{err}</div>}

      {showAdd && (
        <form onSubmit={handleCreate} className="bg-white p-5 rounded-xl border border-slate-200 grid sm:grid-cols-3 gap-3 text-sm">
          <input required placeholder="SKU (e.g. GRO-099)" value={form.sku} onChange={(e) => setForm({ ...form, sku: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <input required placeholder="Product Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <input required placeholder="Category" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} className="px-3 py-2 border rounded-lg" />
          <input type="number" step="0.01" required placeholder="Price" value={form.unit_price} onChange={(e) => setForm({ ...form, unit_price: Number(e.target.value) })} className="px-3 py-2 border rounded-lg" />
          <input type="number" step="0.01" required placeholder="Cost" value={form.unit_cost} onChange={(e) => setForm({ ...form, unit_cost: Number(e.target.value) })} className="px-3 py-2 border rounded-lg" />
          <select value={form.demand_pattern} onChange={(e) => setForm({ ...form, demand_pattern: e.target.value })} className="px-3 py-2 border rounded-lg">
            <option value="regular">regular</option>
            <option value="fast">fast</option>
            <option value="slow">slow</option>
            <option value="intermittent">intermittent</option>
            <option value="seasonal">seasonal</option>
          </select>
          <div className="sm:col-span-3 flex justify-end">
            <button type="submit" className="px-4 py-2 rounded-lg bg-blue-600 text-white font-medium">
              Save Product
            </button>
          </div>
        </form>
      )}

      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 text-xs text-slate-500 border-b border-slate-200">
            <tr>
              <th className="px-4 py-3">SKU</th>
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">Category</th>
              <th className="px-4 py-3">Pattern</th>
              <th className="px-4 py-3 text-right">Price</th>
              <th className="px-4 py-3 text-right">Cost</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {products.map((p) => (
              <tr key={p.id}>
                <td className="px-4 py-3 font-mono text-xs text-slate-500">{p.sku}</td>
                <td className="px-4 py-3 font-medium text-slate-900">{p.name}</td>
                <td className="px-4 py-3 text-slate-600">{p.category}</td>
                <td className="px-4 py-3">
                  <span className="px-2 py-0.5 rounded bg-slate-100 text-xs text-slate-700">
                    {p.demand_pattern}
                  </span>
                </td>
                <td className="px-4 py-3 text-right">₹{Number(p.unit_price).toFixed(2)}</td>
                <td className="px-4 py-3 text-right text-slate-500">₹{Number(p.unit_cost).toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </AppShell>
  );
}
