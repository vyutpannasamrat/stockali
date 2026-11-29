import axios from "axios";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export const api = axios.create({
  baseURL: API_BASE,
  headers: { "Content-Type": "application/json" },
});

api.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("stockali_token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

// ── Auth ──────────────────────────────────────────────────────────────────────
export interface TokenResponse {
  access_token: string;
  token_type: string;
  role: string;
  username: string;
  user_id: string;
}

export async function login(username: string, password: string): Promise<TokenResponse> {
  const form = new URLSearchParams({ username, password });
  const res = await api.post<TokenResponse>("/api/v1/auth/login", form, {
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
  });
  return res.data;
}

export async function register(username: string, password: string, role: string) {
  const res = await api.post("/api/v1/auth/register", { username, password, role });
  return res.data;
}

// ── Health ────────────────────────────────────────────────────────────────────
export async function getHealth() {
  const res = await api.get("/api/v1/health");
  return res.data;
}

// ── Stores & Geospatial ───────────────────────────────────────────────────────
export async function getStores(params?: { lat?: number; lon?: number; radius_km?: number }) {
  const res = await api.get("/api/v1/stores", { params });
  return res.data;
}

export async function getStoresGeoJSON() {
  const res = await api.get("/api/v1/stores/geojson");
  return res.data;
}

// ── Products ──────────────────────────────────────────────────────────────────
export async function getProducts(params?: { q?: string; category?: string; limit?: number }) {
  const res = await api.get("/api/v1/products", { params });
  return res.data;
}

export async function getCategories(): Promise<string[]> {
  const res = await api.get<string[]>("/api/v1/products/categories");
  return res.data;
}

export async function getProductDetail(productId: string, params?: { lat?: number; lon?: number }) {
  const res = await api.get(`/api/v1/products/${productId}`, { params });
  return res.data;
}

export async function createProduct(payload: {
  sku: string;
  name: string;
  category: string;
  description?: string;
  unit_price: number;
  unit_cost: number;
  demand_pattern: string;
}) {
  const res = await api.post("/api/v1/products", payload);
  return res.data;
}

// ── Inventory & Sales ─────────────────────────────────────────────────────────
export async function getInventory(
  storeId: string,
  params?: { status_filter?: string; q?: string }
) {
  const res = await api.get(`/api/v1/inventory/${storeId}`, { params });
  return res.data;
}

export async function updateInventory(
  storeId: string,
  productId: string,
  payload: {
    current_stock: number;
    reorder_point?: number;
    lead_time_days?: number;
    pending_orders?: number;
  }
) {
  const res = await api.put(`/api/v1/inventory/${storeId}/${productId}`, payload);
  return res.data;
}

export async function getStoreSales(storeId: string, params?: { product_id?: string; days?: number }) {
  const res = await api.get(`/api/v1/sales/${storeId}`, { params });
  return res.data;
}

export async function recordSale(payload: {
  store_id: string;
  product_id: string;
  sale_date: string;
  units_sold: number;
  price: number;
  is_promo?: boolean;
}) {
  const res = await api.post("/api/v1/sales", payload);
  return res.data;
}

// ── Customer Signals & Restock Requests ───────────────────────────────────────
export async function recordCustomerEvent(payload: {
  store_id?: string | null;
  product_id: string;
  session_id: string;
  event_type: "view" | "search" | "oos_search" | "notify_me" | "unavailable_pickup";
}) {
  const res = await api.post("/api/v1/signals/events", payload);
  return res.data;
}

export async function createRestockRequest(payload: {
  store_id: string;
  product_id: string;
  session_id?: string;
}) {
  const res = await api.post("/api/v1/signals/restock-requests", payload);
  return res.data;
}

export async function getRestockRequests(params?: { store_id?: string; status_filter?: string }) {
  const res = await api.get("/api/v1/signals/restock-requests", { params });
  return res.data;
}

export async function getSignalsSummary(params?: { store_id?: string; days?: number }) {
  const res = await api.get("/api/v1/signals/summary", { params });
  return res.data;
}

// ── Forecasts & ML ────────────────────────────────────────────────────────────
export async function generateForecasts(payload?: {
  tiers?: string[];
  horizon_days?: number;
  run_evaluation?: boolean;
}) {
  const res = await api.post("/api/v1/forecasts/generate", payload || {});
  return res.data;
}

export async function getStoreForecasts(
  storeId: string,
  params?: { product_id?: string; model_tier?: string; model_name?: string }
) {
  const res = await api.get(`/api/v1/forecasts/store/${storeId}`, { params });
  return res.data;
}

export async function getModelPerformance() {
  const res = await api.get("/api/v1/forecasts/models/performance");
  return res.data;
}

export async function getFeatureImportance(model_tier = "F2", model_name = "lgbm") {
  const res = await api.get("/api/v1/forecasts/models/feature-importance", {
    params: { model_tier, model_name },
  });
  return res.data;
}

export async function compareModels() {
  const res = await api.get("/api/v1/forecasts/compare");
  return res.data;
}

// ── Analytics & Admin ─────────────────────────────────────────────────────────
export async function getDashboard(store_id?: string) {
  const res = await api.get("/api/v1/analytics/dashboard", {
    params: store_id ? { store_id } : undefined,
  });
  return res.data;
}

export async function getStockoutAlerts(store_id?: string) {
  const res = await api.get("/api/v1/analytics/stockouts", {
    params: store_id ? { store_id } : undefined,
  });
  return res.data;
}

export async function getReplenishment(params?: { store_id?: string; only_reorder?: boolean }) {
  const res = await api.get("/api/v1/analytics/replenishment", { params });
  return res.data;
}

export async function getAdminOverview() {
  const res = await api.get("/api/v1/analytics/admin/overview");
  return res.data;
}

// ── GraphX Intelligence (Phase 3) ─────────────────────────────────────────────
export type GraphType = "product-association" | "store-product" | "customer-interest";

export async function getGraphs() {
  const res = await api.get("/api/v1/graphs");
  return res.data;
}

export async function getGraphRuns(limit = 20) {
  const res = await api.get("/api/v1/graphs/runs", { params: { limit } });
  return res.data;
}

export async function getGraphSummary(graphType: GraphType, runId?: string) {
  const res = await api.get(`/api/v1/graphs/${graphType}/summary`, {
    params: runId ? { run_id: runId } : undefined,
  });
  return res.data;
}

export async function getGraphCommunities(graphType: GraphType, limit = 30) {
  const res = await api.get(`/api/v1/graphs/${graphType}/communities`, { params: { limit } });
  return res.data;
}

export async function getGraphSubgraph(
  graphType: GraphType,
  params?: {
    community_id?: number;
    vertex_type?: string;
    min_weight?: number;
    search?: string;
    max_edges?: number;
  }
) {
  const res = await api.get(`/api/v1/graphs/${graphType}/subgraph`, { params });
  return res.data;
}

export async function getVertexNeighbors(graphType: GraphType, vertexId: string | number, limit = 50) {
  const res = await api.get(`/api/v1/graphs/${graphType}/vertices/${vertexId}/neighbors`, {
    params: { limit },
  });
  return res.data;
}
