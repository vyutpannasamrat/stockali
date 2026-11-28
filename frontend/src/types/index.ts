// Shared TypeScript types for STOCKALI

export type SignalTier = "F0" | "F0+" | "F1" | "F2" | "F3";
export type UserRole = "admin" | "retailer";

export interface Store {
  id: string;
  name: string;
  region: string;
  address: string;
  latitude: number;
  longitude: number;
}

export interface Product {
  id: string;
  sku: string;
  name: string;
  category: string;
  unit_price: number;
}

export interface InventoryItem {
  store_id: string;
  product_id: string;
  quantity_on_hand: number;
  reorder_point: number;
  lead_time_days: number;
  updated_at: string;
  product?: Product;
  store?: Store;
}

export interface Sale {
  id: string;
  store_id: string;
  product_id: string;
  units_sold: number;
  revenue: number;
  sale_date: string;
}

export interface DemandSignal {
  id: string;
  store_id: string;
  product_id: string;
  views: number;
  search_count: number;
  out_of_stock_searches: number;
  notify_me_requests: number;
  unavailable_pickup: number;
  signal_date: string;
  /** Always SYNTHETIC — signals are estimated, not observed */
  data_note: string;
}

export interface Forecast {
  id: string;
  store_id: string;
  product_id: string;
  model_tier: SignalTier;
  model_name: string;
  horizon_days: number;
  predicted_units: number;
  confidence_lower: number;
  confidence_upper: number;
  created_at: string;
}

export interface ModelEvaluation {
  model_tier: SignalTier;
  model_name: string;
  horizon_days: number;
  wape: number;
  mase: number;
  cv_scheme: string;
  evaluated_at: string;
  /** Always includes synthetic data disclaimer */
  disclaimer: string;
}

export interface StockoutAlert {
  store_id: string;
  product_id: string;
  store_name: string;
  product_name: string;
  quantity_on_hand: number;
  reorder_point: number;
  days_until_stockout: number | null;
  risk_level: "critical" | "high" | "medium";
}

export interface AuthUser {
  username: string;
  role: UserRole;
  token: string;
}
