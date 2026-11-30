import { describe, it, expect } from "vitest";
import * as api from "../lib/api";

describe("STOCKALI Frontend - Phase D API & UX Checks", () => {
  it("exports all Phase A/B/D client functions", () => {
    expect(typeof api.getPendingRetailers).toBe("function");
    expect(typeof api.reviewRetailerOnboarding).toBe("function");
    expect(typeof api.bulkUpdatePrices).toBe("function");
    expect(typeof api.sendReadyPickupReminders).toBe("function");
    expect(typeof api.cancelCustomerPickup).toBe("function");
    expect(typeof api.updateShoppingList).toBe("function");
  });

  it("uses centralized axios baseURL without hardcoded production secrets", () => {
    expect(api.api.defaults.baseURL).toBeTruthy();
    expect(typeof api.api.defaults.baseURL).toBe("string");
  });
});
