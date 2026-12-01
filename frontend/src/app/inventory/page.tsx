"use client";

import React, { useEffect, useState } from "react";
import { Plus, Save, ShoppingCart } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import {
  getApiErrorMessage,
  getInventory,
  getProducts,
  getRetailerStores,
  linkRetailerCatalogProduct,
  recordSale,
  updateInventory,
} from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export default function InventoryPage() {
  const { t } = useI18n();
  const [stores, setStores] = useState<any[]>([]);
  const [catalogProducts, setCatalogProducts] = useState<any[]>([]);
  const [storeId, setStoreId] = useState("");
  const [newProductId, setNewProductId] = useState("");
  const [newProductStock, setNewProductStock] = useState(25);
  const [items, setItems] = useState<any[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [query, setQuery] = useState("");
  const [editing, setEditing] = useState<Record<string, number>>({});
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  async function loadStores() {
    setErr(null);
    try {
      const [st, prods] = await Promise.all([getRetailerStores(), getProducts({ limit: 100 })]);
      setStores(st);
      setCatalogProducts(prods);
      if (prods.length > 0) setNewProductId(prods[0].id);
      if (st.length > 0) {
        setStoreId(st[0].id);
        await loadInv(st[0].id);
      } else {
        setErr("No stores are currently assigned to your retailer account.");
        setLoading(false);
      }
    } catch (e: any) {
      setErr(getApiErrorMessage(e, "Unable to load your stores. Sign in as a retailer or admin."));
      setLoading(false);
    }
  }

  async function handleLinkProduct(e: React.FormEvent) {
    e.preventDefault();
    if (!storeId || !newProductId) return;
    setMsg(null);
    setErr(null);
    try {
      await linkRetailerCatalogProduct({
        store_id: storeId,
        product_id: newProductId,
        current_stock: Number(newProductStock) || 0,
        reorder_point: 10,
      });
      setMsg("Product added/linked to store inventory.");
      await loadInv(storeId, statusFilter, query);
    } catch (e: any) {
      setErr(getApiErrorMessage(e, "Failed to add product to store."));
    }
  }

  async function loadInv(sid: string, status?: string, q?: string) {
    setLoading(true);
    try {
      const data = await getInventory(sid, {
        status_filter: status || undefined,
        q: q || undefined,
      });
      setItems(data);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadStores();
  }, []);

  async function handleSaveStock(item: any) {
    setMsg(null);
    setErr(null);
    const newStock = editing[item.product_id] ?? item.current_stock;
    try {
      await updateInventory(storeId, item.product_id, { current_stock: newStock });
      setMsg(`Updated ${item.product_name} stock to ${newStock}.`);
      await loadInv(storeId, statusFilter, query);
    } catch (e: any) {
      setErr(e?.response?.data?.detail || "Sign in as retailer or admin to update inventory.");
    }
  }

  async function handleQuickSale(item: any) {
    setMsg(null);
    setErr(null);
    try {
      await recordSale({
        store_id: storeId,
        product_id: item.product_id,
        sale_date: new Date().toISOString().slice(0, 10),
        units_sold: 1,
        price: Number(item.unit_price || 100),
      });
      setMsg(`Recorded 1 unit sale for ${item.product_name}.`);
      await loadInv(storeId, statusFilter, query);
    } catch (e: any) {
      setErr(e?.response?.data?.detail || "Sign in as retailer or admin to record sales.");
    }
  }

  return (
    <AppShell
      title={t("inventory.title")}
      subtitle={t("inventory.subtitle")}
    >
      <div className="bg-white p-4 rounded-xl border border-slate-200 flex flex-wrap gap-3 items-center">
        <select
          value={storeId}
          onChange={(e) => {
            setStoreId(e.target.value);
            loadInv(e.target.value, statusFilter, query);
          }}
          className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
        >
          {stores.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </select>

        <select
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            loadInv(storeId, e.target.value, query);
          }}
          className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
        >
          <option value="">All Statuses</option>
          <option value="out_of_stock">Out of Stock</option>
          <option value="low_stock">Low Stock</option>
          <option value="in_stock">In Stock</option>
        </select>

        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Filter SKU or name..."
          className="px-3 py-2 rounded-lg border border-slate-300 text-sm flex-1 min-w-[180px]"
        />
        <button
          onClick={() => loadInv(storeId, statusFilter, query)}
          className="px-4 py-2 rounded-lg bg-slate-900 text-white text-sm font-medium"
        >
          Apply
        </button>
      </div>

      {storeId && catalogProducts.length > 0 && (
        <form onSubmit={handleLinkProduct} className="bg-white p-4 rounded-xl border border-slate-200 flex flex-wrap gap-3 items-center">
          <span className="text-xs font-semibold text-slate-700 flex items-center gap-1.5">
            <Plus className="w-4 h-4 text-blue-600" /> Add Product to Store
          </span>
          <select
            aria-label="Select catalog product to add"
            value={newProductId}
            onChange={(e) => setNewProductId(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white flex-1 min-w-[220px]"
          >
            {catalogProducts.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.sku})
              </option>
            ))}
          </select>
          <input
            aria-label="Initial stock quantity"
            type="number"
            min={0}
            value={newProductStock}
            onChange={(e) => setNewProductStock(Number(e.target.value))}
            className="w-28 px-3 py-2 rounded-lg border border-slate-300 text-sm"
            placeholder="Stock"
          />
          <button
            type="submit"
            className="min-h-[40px] px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-semibold"
          >
            Add / Link Product
          </button>
        </form>
      )}

      {msg && (
        <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800">
          {msg}
        </div>
      )}
      {err && (
        <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">
          {err}
        </div>
      )}

      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading inventory...</div>
        ) : (
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-xs text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">SKU</th>
                <th className="px-4 py-3">Product</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Reorder Pt</th>
                <th className="px-4 py-3 text-right">Current Stock</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((item) => (
                <tr key={item.id}>
                  <td className="px-4 py-3 font-mono text-xs text-slate-500">{item.sku}</td>
                  <td className="px-4 py-3 font-medium text-slate-900">{item.product_name}</td>
                  <td className="px-4 py-3 text-slate-600">{item.category}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`px-2 py-0.5 rounded-full text-xs font-semibold ${
                        item.stock_status === "out_of_stock"
                          ? "bg-red-100 text-red-800"
                          : item.stock_status === "low_stock"
                          ? "bg-amber-100 text-amber-800"
                          : "bg-emerald-100 text-emerald-800"
                      }`}
                    >
                      {item.stock_status.replace("_", " ")}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right text-slate-500">{item.reorder_point}</td>
                  <td className="px-4 py-3 text-right">
                    <input
                      type="number"
                      min="0"
                      value={editing[item.product_id] ?? item.current_stock}
                      onChange={(e) =>
                        setEditing({ ...editing, [item.product_id]: Number(e.target.value) })
                      }
                      className="w-20 px-2 py-1 border border-slate-300 rounded text-right"
                    />
                  </td>
                  <td className="px-4 py-3 text-right space-x-2 whitespace-nowrap">
                    <button
                      onClick={() => handleSaveStock(item)}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-blue-600 hover:bg-blue-500 text-white text-xs"
                    >
                      <Save className="w-3 h-3" /> Save
                    </button>
                    <button
                      onClick={() => handleQuickSale(item)}
                      disabled={item.current_stock === 0}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-300 hover:bg-slate-50 text-xs disabled:opacity-40"
                    >
                      <ShoppingCart className="w-3 h-3" /> -1 Sale
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </AppShell>
  );
}
