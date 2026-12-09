import axios from "axios";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL !== undefined
    ? process.env.NEXT_PUBLIC_API_URL
    : "http://localhost:8000";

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

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (
      typeof window !== "undefined" &&
      error?.response?.status === 401 &&
      !String(error?.config?.url || "").includes("/auth/login")
    ) {
      const hadToken = Boolean(localStorage.getItem("stockali_token"));
      localStorage.removeItem("stockali_token");
      localStorage.removeItem("stockali_username");
      localStorage.removeItem("stockali_role");
      if (hadToken) {
        window.dispatchEvent(new CustomEvent("stockali:session-expired"));
      }
    }
    return Promise.reject(error);
  }
);

export function isForbiddenError(error: any): boolean {
  const status = error?.response?.status;
  return status === 401 || status === 403;
}

export function getApiErrorMessage(error: any, fallback = "Something went wrong. Please try again."): string {
  const detail = error?.response?.data?.detail;
  if (typeof detail === "string" && detail.trim()) return detail;
  if (error?.message === "Network Error") return "Unable to reach the server. Please check your connection and try again.";
  return fallback;
}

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

export async function register(
  username: string,
  password: string,
  role: string,
  businessInfo?: {
    business_name?: string;
    business_category?: string;
    gst_number?: string;
    contact_phone?: string;
    city?: string;
  }
) {
  const res = await api.post("/api/v1/auth/register", {
    username,
    password,
    role,
    ...(businessInfo || {}),
  });
  return res.data;
}

// ── Health ────────────────────────────────────────────────────────────────────
export async function getHealth() {
  const res = await api.get("/api/v1/health");
  return res.data;
}

// ── Stores & Geospatial ───────────────────────────────────────────────────────
export interface StoreQueryParams {
  lat?: number;
  lon?: number;
  radius_km?: number;
  store_type?: string;
  in_stock_only?: boolean;
  limit?: number;
}

export async function getStores(params?: StoreQueryParams) {
  const res = await api.get("/api/v1/stores", { params });
  return res.data;
}

export async function getStoresGeoJSON(params?: StoreQueryParams) {
  const res = await api.get("/api/v1/stores/geojson", { params });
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
  store_id?: string;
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

// ── B2C Customer Portal & Price Comparison ────────────────────────────────────
export async function autocompleteProducts(q: string) {
  const res = await api.get("/api/v1/products/autocomplete", { params: { q } });
  return res.data;
}

export async function getPopularSearches() {
  const res = await api.get("/api/v1/products/popular-searches");
  return res.data;
}

export async function compareProductPrices(productId: string, params?: Record<string, any>) {
  const res = await api.get("/api/v1/products/compare", { params: { product_id: productId, ...params } });
  return res.data;
}

export async function getCustomerProfile() {
  const res = await api.get("/api/v1/customer/profile");
  return res.data;
}

export async function updateCustomerProfile(payload: Record<string, any>) {
  const res = await api.put("/api/v1/customer/profile", payload);
  return res.data;
}

export async function verifyCustomerContact(payload: { channel: "phone" | "email"; target: string; demo_otp?: string }) {
  const res = await api.post("/api/v1/customer/verify-contact", payload);
  return res.data;
}

export async function getPublicStoreProfile(storeId: string) {
  const res = await api.get(`/api/v1/customer/stores/${storeId}/profile`);
  return res.data;
}

export async function getLocalTrends(days = 30) {
  const res = await api.get("/api/v1/customer/trends", { params: { days } });
  return res.data;
}

export async function getCustomerHighlights() {
  const res = await api.get("/api/v1/customer/highlights");
  return res.data;
}

export async function getShoppingLists() {
  const res = await api.get("/api/v1/customer/shopping-lists");
  return res.data;
}

export async function createShoppingList(payload: {
  store_id: string;
  title: string;
  shopkeeper_notes?: string;
  allow_substitutions?: boolean;
  items: { product_id: string; quantity: number; acceptable_substitution?: string }[];
}) {
  const res = await api.post("/api/v1/customer/shopping-lists", payload);
  return res.data;
}

export async function submitShoppingList(listId: string) {
  const res = await api.post(`/api/v1/customer/shopping-lists/${listId}/submit`);
  return res.data;
}

export async function getCustomerPickups() {
  const res = await api.get("/api/v1/customer/pickups");
  return res.data;
}

export async function cancelCustomerPickup(pickupId: string) {
  const res = await api.post(`/api/v1/customer/pickups/${pickupId}/cancel`);
  return res.data;
}

export async function getCustomerNotifications() {
  const res = await api.get("/api/v1/customer/notifications");
  return res.data;
}

export async function markNotificationRead(notifId: string) {
  const res = await api.post(`/api/v1/customer/notifications/${notifId}/read`);
  return res.data;
}

// ── B2B Retailer Operations, DS & Observatory ─────────────────────────────────
export async function getRetailerPickups() {
  const res = await api.get("/api/v1/retailer/pickups");
  return res.data;
}

export async function updateRetailerPickupStatus(pickupId: string, status: string, shopkeeper_notes?: string) {
  const res = await api.post(`/api/v1/retailer/pickups/${pickupId}/status`, { status, shopkeeper_notes });
  return res.data;
}

export async function getRetailerBatches() {
  const res = await api.get("/api/v1/retailer/batches");
  return res.data;
}

export async function createRetailerBatch(payload: Record<string, any>) {
  const res = await api.post("/api/v1/retailer/batches", payload);
  return res.data;
}

export async function getRetailerMovements() {
  const res = await api.get("/api/v1/retailer/movements");
  return res.data;
}

export async function recordRetailerMovement(payload: Record<string, any>) {
  const res = await api.post("/api/v1/retailer/movements", payload);
  return res.data;
}

export async function getRetailerPrices() {
  const res = await api.get("/api/v1/retailer/prices");
  return res.data;
}

export async function getRetailerDiscounts() {
  const res = await api.get("/api/v1/retailer/discounts");
  return res.data;
}

export async function decideDiscount(recId: string, decision: string, publish = false) {
  const res = await api.post(`/api/v1/retailer/discounts/${recId}/decision`, { decision, publish });
  return res.data;
}

export async function getRestockCategories() {
  const res = await api.get("/api/v1/retailer/restock-categories");
  return res.data;
}

export async function getRetailerHighlights() {
  const res = await api.get("/api/v1/retailer/highlights");
  return res.data;
}

export async function decideHighlight(hlId: string, decision: string, publish = false) {
  const res = await api.post(`/api/v1/retailer/highlights/${hlId}/decision`, { decision, publish });
  return res.data;
}

export async function getRetailerVerification() {
  const res = await api.get("/api/v1/retailer/verification");
  return res.data;
}

export async function getRetailerStaff() {
  const res = await api.get("/api/v1/retailer/staff");
  return res.data;
}

export async function getAbcXyz() {
  const res = await api.get("/api/v1/ds/abc-xyz");
  return res.data;
}

export async function getInventoryHealth() {
  const res = await api.get("/api/v1/ds/inventory-health");
  return res.data;
}

export async function getAnomalies() {
  const res = await api.get("/api/v1/ds/anomalies");
  return res.data;
}

export async function getObservabilityStatus() {
  const res = await api.get("/api/v1/observability/status");
  return res.data;
}

export async function getSparkReconciliation() {
  const res = await api.get("/api/v1/observability/spark/reconciliation");
  return res.data;
}

export async function triggerScheduledPipeline(includeMedallion: boolean = true) {
  const res = await api.post(`/api/v1/observability/scheduler/run?include_medallion=${includeMedallion}`);
  return res.data;
}


export async function updateShoppingList(
  listId: string,
  payload: { title?: string; shopkeeper_notes?: string; items?: { product_id: string; quantity: number }[] }
) {
  const res = await api.patch(`/api/v1/customer/shopping-lists/${listId}`, payload);
  return res.data;
}

export async function removeShoppingListItem(listId: string, itemId: string) {
  const res = await api.delete(`/api/v1/customer/shopping-lists/${listId}/items/${itemId}`);
  return res.data;
}

export async function getPriceHistory(storeId: string, productId: string) {
  const res = await api.get(`/api/v1/retailer/prices/${storeId}/${productId}/history`);
  return res.data;
}

export async function deleteShoppingList(listId: string) {
  const res = await api.delete(`/api/v1/customer/shopping-lists/${listId}`);
  return res.data;
}

export async function respondToSubstitution(pickupId: string, itemId: string, accept: boolean) {
  const res = await api.post(`/api/v1/customer/pickups/${pickupId}/substitution-response`, {
    item_id: itemId,
    accept,
  });
  return res.data;
}

export async function markAllNotificationsRead() {
  const res = await api.post("/api/v1/customer/notifications/read-all");
  return res.data;
}

export async function deleteCustomerAccount() {
  const res = await api.delete("/api/v1/customer/account");
  return res.data;
}

export async function getRetailerRestockTrends() {
  const res = await api.get("/api/v1/retailer/restock-trends");
  return res.data;
}

export async function updateStockThresholds(
  storeId: string,
  productId: string,
  payload: { reorder_point?: number; safety_stock?: number; max_stock_level?: number }
) {
  const res = await api.patch(`/api/v1/retailer/thresholds/${storeId}/${productId}`, payload);
  return res.data;
}

export async function getAdminVerifications() {
  const res = await api.get("/api/v1/admin/verifications");
  return res.data;
}

export async function reviewAdminVerification(storeId: string, decision: string, note: string) {
  const res = await api.post(`/api/v1/admin/verifications/${storeId}/review`, { decision, note });
  return res.data;
}

export async function getAdminStaleInventory() {
  const res = await api.get("/api/v1/admin/stale-inventory");
  return res.data;
}

export async function getAdminSupportRequests() {
  const res = await api.get("/api/v1/admin/support-requests");
  return res.data;
}

export async function resolveAdminSupportRequest(reqId: string, status: string, resolution_notes: string) {
  const res = await api.post(`/api/v1/admin/support-requests/${reqId}/resolve`, { status, resolution_notes });
  return res.data;
}

export async function getAdminAuditLogs() {
  const res = await api.get("/api/v1/admin/audit-logs");
  return res.data;
}

export async function validateAdminCatalog() {
  const res = await api.get("/api/v1/admin/catalog/validate");
  return res.data;
}

export async function mergeAdminCategories(source_category: string, target_category: string) {
  const res = await api.post("/api/v1/admin/categories/merge", { source_category, target_category });
  return res.data;
}

export async function purgeCustomerEventsRetention(retention_days = 365) {
  const res = await api.post("/api/v1/admin/retention/purge", { retention_days });
  return res.data;
}

export async function getPendingRetailers() {
  const res = await api.get("/api/v1/admin/retailers/pending");
  return res.data;
}

export async function reviewRetailerOnboarding(userId: string, decision: "approved" | "rejected", note: string) {
  const res = await api.post(`/api/v1/admin/retailers/${userId}/review`, { decision, note });
  return res.data;
}

export async function bulkUpdatePrices(
  storeId: string,
  items: Array<{
    product_id: string;
    selling_price: number;
    purchase_cost: number;
    min_acceptable_price: number;
    discount_pct?: number;
    is_published?: boolean;
  }>
) {
  const res = await api.post("/api/v1/retailer/prices/bulk", { store_id: storeId, items });
  return res.data;
}

export async function sendReadyPickupReminders(minAgeMinutes = 120) {
  const res = await api.post("/api/v1/retailer/pickups/send-reminders", null, {
    params: { min_age_minutes: minAgeMinutes },
  });
  return res.data;
}

export async function getRetailerStores() {
  const res = await api.get("/api/v1/retailer/stores");
  return res.data;
}

export async function linkRetailerCatalogProduct(payload: {
  store_id: string;
  product_id: string;
  current_stock: number;
  reorder_point?: number;
}) {
  const res = await api.post("/api/v1/retailer/catalog/link", payload);
  return res.data;
}

export async function createRetailerStore(payload: {
  name: string;
  region: string;
  address: string;
  latitude?: number;
  longitude?: number;
  business_category?: string;
  opening_hours?: string;
  contact_phone?: string;
}) {
  const res = await api.post("/api/v1/retailer/stores", payload);
  return res.data;
}

export async function uploadVerificationDocument(storeId: string, docType: string, file: File) {
  const form = new FormData();
  form.append("store_id", storeId);
  form.append("doc_type", docType);
  form.append("file", file);
  const res = await api.post("/api/v1/retailer/verification/upload", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return res.data;
}

export async function importCatalogFile(file: File, preview: boolean, storeId?: string) {
  const form = new FormData();
  form.append("file", file);
  form.append("preview", String(preview));
  if (storeId) form.append("store_id", storeId);
  const res = await api.post("/api/v1/retailer/catalog/import-file", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return res.data;
}

export async function reportListing(payload: {
  store_id?: string;
  product_id?: string;
  reason: string;
  details: string;
}) {
  const res = await api.post("/api/v1/customer/reports", payload);
  return res.data;
}

export async function getSupplierOrders() {
  const res = await api.get("/api/v1/supplier/orders");
  return res.data;
}

export async function decideSupplierOrder(
  orderId: string,
  decision: "accept" | "reject" | "dispatch" | "delivered",
  outcome_notes?: string
) {
  const res = await api.post(`/api/v1/supplier/orders/${orderId}/decision`, { decision, outcome_notes });
  return res.data;
}

export async function getRecentSearches() {
  const res = await api.get("/api/v1/customer/recent-searches");
  return res.data;
}

export async function saveRecentSearch(query: string) {
  const res = await api.post("/api/v1/customer/recent-searches", { query });
  return res.data;
}

export async function getPriceScenarios(storeId?: string) {
  const res = await api.get("/api/v1/ds/price-scenarios", { params: storeId ? { store_id: storeId } : undefined });
  return res.data;
}
