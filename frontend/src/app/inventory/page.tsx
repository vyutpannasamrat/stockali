"use client";

import React, { useEffect, useState } from "react";
import { Plus, Save, ShoppingCart } from "lucide-react";
import { AppShell, useSimpleMode } from "@/components/layout/AppShell";
import {
  bulkUpdatePrices,
  createProduct,
  getApiErrorMessage,
  getInventory,
  getProducts,
  getRetailerStores,
  importCatalogFile,
  linkRetailerCatalogProduct,
  recordSale,
  updateInventory,
} from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export default function InventoryPage() {
  const { t } = useI18n();
  const [simpleMode] = useSimpleMode();
  const [stores, setStores] = useState<any[]>([]);
  const [catalogProducts, setCatalogProducts] = useState<any[]>([]);
  const [storeId, setStoreId] = useState("");
  const [addMode, setAddMode] = useState<"link" | "create">("link");
  const [newProductId, setNewProductId] = useState("");
  const [newProductStock, setNewProductStock] = useState(25);
  const [newProductPrice, setNewProductPrice] = useState(120);
  const [newSku, setNewSku] = useState("");
  const [newName, setNewName] = useState("");
  const [newCategory, setNewCategory] = useState("Groceries");
  const [newCost, setNewCost] = useState(80);
  const [publishListing, setPublishListing] = useState(true);
  const [items, setItems] = useState<any[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [query, setQuery] = useState("");
  const [editing, setEditing] = useState<Record<string, number>>({});
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importPreview, setImportPreview] = useState<any | null>(null);
  const [importing, setImporting] = useState(false);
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
    if (!storeId) return;
    setMsg(null);
    setErr(null);
    try {
      let targetProductId = newProductId;
      if (addMode === "create") {
        const created = await createProduct({
          sku: newSku.trim(),
          name: newName.trim(),
          category: newCategory.trim() || "Groceries",
          unit_price: Number(newProductPrice) || 100,
          unit_cost: Number(newCost) || 60,
          demand_pattern: "regular",
          store_id: storeId,
        });
        targetProductId = created.id;
        setCatalogProducts((prev) => [created, ...prev]);
        setNewSku("");
        setNewName("");
      }
      if (!targetProductId) return;
      await linkRetailerCatalogProduct({
        store_id: storeId,
        product_id: targetProductId,
        current_stock: Number(newProductStock) || 0,
        reorder_point: 10,
      });
      await bulkUpdatePrices(storeId, [
        {
          product_id: targetProductId,
          selling_price: Number(newProductPrice) || 100,
          purchase_cost: Number(newCost) || 60,
          min_acceptable_price: Math.max(1, Number(newCost) || 60),
          discount_pct: 0,
          is_published: publishListing,
        },
      ]);
      setMsg(
        addMode === "create"
          ? `Created, stocked, priced, and ${publishListing ? "published" : "saved"} product in store.`
          : `Linked, stocked, and ${publishListing ? "published" : "saved"} product in store.`
      );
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
          aria-label="Select store"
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
          aria-label="Filter stock status"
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

      {storeId && (
        <form onSubmit={handleLinkProduct} className={`bg-white p-4 rounded-xl border border-slate-200 space-y-3 ${simpleMode ? "text-base" : "text-sm"}`}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-semibold text-slate-700 flex items-center gap-1.5">
              <Plus className="w-4 h-4 text-blue-600" /> Add or Create Store Product
            </span>
            <div className="flex gap-1.5">
              <button
                type="button"
                onClick={() => setAddMode("link")}
                className={`px-3 py-1 rounded-md text-xs font-semibold ${addMode === "link" ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-700"}`}
              >
                Link Catalog SKU
              </button>
              <button
                type="button"
                onClick={() => setAddMode("create")}
                className={`px-3 py-1 rounded-md text-xs font-semibold ${addMode === "create" ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-700"}`}
              >
                Create New SKU
              </button>
            </div>
          </div>

          <div className="flex flex-wrap gap-3 items-center">
            {addMode === "link" ? (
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
            ) : (
              <>
                <input
                  required
                  aria-label="New SKU"
                  placeholder="SKU (e.g. RET-101)"
                  value={newSku}
                  onChange={(e) => setNewSku(e.target.value)}
                  className="w-36 px-3 py-2 rounded-lg border border-slate-300 text-sm"
                />
                <input
                  required
                  aria-label="New Product Name"
                  placeholder="Product Name"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  className="flex-1 min-w-[180px] px-3 py-2 rounded-lg border border-slate-300 text-sm"
                />
                <input
                  required
                  aria-label="Product Category"
                  placeholder="Category"
                  value={newCategory}
                  onChange={(e) => setNewCategory(e.target.value)}
                  className="w-36 px-3 py-2 rounded-lg border border-slate-300 text-sm"
                />
              </>
            )}

            <input
              aria-label="Initial stock quantity"
              type="number"
              min={0}
              value={newProductStock}
              onChange={(e) => setNewProductStock(Number(e.target.value))}
              className="w-24 px-3 py-2 rounded-lg border border-slate-300 text-sm"
              placeholder="Stock"
            />
            <input
              aria-label="Selling price"
              type="number"
              step="0.01"
              min={1}
              value={newProductPrice}
              onChange={(e) => setNewProductPrice(Number(e.target.value))}
              className="w-28 px-3 py-2 rounded-lg border border-slate-300 text-sm"
              placeholder="Price (₹)"
            />
            {addMode === "create" && (
              <input
                aria-label="Purchase cost"
                type="number"
                step="0.01"
                min={1}
                value={newCost}
                onChange={(e) => setNewCost(Number(e.target.value))}
                className="w-24 px-3 py-2 rounded-lg border border-slate-300 text-sm"
                placeholder="Cost"
              />
            )}
            <label className="flex items-center gap-1.5 text-xs text-slate-700 font-medium">
              <input
                type="checkbox"
                checked={publishListing}
                onChange={(e) => setPublishListing(e.target.checked)}
              />
              Publish
            </label>
            <button
              type="submit"
              className={`min-h-[40px] px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-semibold ${simpleMode ? "text-base px-5" : "text-sm"}`}
            >
              {addMode === "create" ? "Create & Publish" : "Add / Publish"}
            </button>
          </div>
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

      {!simpleMode && storeId && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-slate-900">Import Catalog via Excel (.xlsx) or CSV</h2>
              <p className="text-xs text-slate-500">
                Required columns: <code className="font-mono">sku</code>, <code className="font-mono">name</code> (optional: <code className="font-mono">category, unit_price, unit_cost, current_stock</code>). Invalid rows roll back atomically.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <input
                type="file"
                accept=".csv,.xlsx"
                aria-label="Upload CSV or Excel catalog file"
                onChange={(e) => {
                  setImportFile(e.target.files?.[0] || null);
                  setImportPreview(null);
                }}
                className="text-xs text-slate-600"
              />
              <button
                type="button"
                disabled={!importFile || importing}
                onClick={async () => {
                  if (!importFile) return;
                  setImporting(true);
                  setErr(null);
                  setMsg(null);
                  try {
                    const prev = await importCatalogFile(importFile, true, storeId);
                    setImportPreview(prev);
                  } catch (e: any) {
                    setErr(getApiErrorMessage(e, "Failed to preview spreadsheet."));
                  } finally {
                    setImporting(false);
                  }
                }}
                className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              >
                Preview File
              </button>
              <button
                type="button"
                disabled={!importFile || importing}
                onClick={async () => {
                  if (!importFile) return;
                  setImporting(true);
                  setErr(null);
                  setMsg(null);
                  try {
                    const res = await importCatalogFile(importFile, false, storeId);
                    setMsg(`Imported ${res.created} new SKUs (${res.linked_to_store} linked to store, ${res.skipped_duplicates} duplicates skipped).`);
                    setImportPreview(null);
                    setImportFile(null);
                    await loadInv(storeId);
                  } catch (e: any) {
                    const detail = e?.response?.data?.detail;
                    if (detail?.errors?.length) {
                      setErr(
                        `${detail.message} ` +
                          detail.errors.slice(0, 5).map((er: any) => `Row ${er.row} (${er.field}): ${er.message}`).join(" | ")
                      );
                    } else {
                      setErr(getApiErrorMessage(e, "Spreadsheet import failed."));
                    }
                  } finally {
                    setImporting(false);
                  }
                }}
                className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold disabled:opacity-50"
              >
                Commit Import
              </button>
            </div>
          </div>
          {importPreview && (
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1.5">
              <div className="font-semibold text-slate-800">
                Preview: {importPreview.total_rows} rows · {importPreview.valid_count} new · {importPreview.duplicate_count} existing · {importPreview.error_count} errors
              </div>
              {importPreview.errors?.length > 0 && (
                <div className="text-red-700">
                  {importPreview.errors.slice(0, 5).map((er: any, idx: number) => (
                    <div key={idx}>Row {er.row} [{er.field}]: {er.message}</div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      <div
        tabIndex={0}
        role="region"
        aria-label="Store inventory table"
        className="bg-white rounded-xl border border-slate-200 overflow-x-auto focus:outline-none focus:ring-2 focus:ring-blue-500"
      >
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
                      aria-label={`Stock quantity for ${item.product_name}`}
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
