import React from "react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import {
  formatCurrencyINR,
  I18nProvider,
  MESSAGES,
  SupportedLang,
} from "../lib/i18n";
import { AppShell } from "../components/layout/AppShell";
import { ErrorBanner } from "../components/ui/FeedbackStates";
import { ResearchDisclaimer } from "../components/synthetic-badge";

vi.mock("next/navigation", () => ({
  usePathname: () => "/forecasts",
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

describe("STOCKALI EN / TE / HI / PA Localization Parity & Workflows", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("has identical translation key sets and non-empty values across en, te, hi, pa", () => {
    const enKeys = Object.keys(MESSAGES.en).sort();
    expect(enKeys.length).toBeGreaterThanOrEqual(80);

    (["te", "hi", "pa"] as SupportedLang[]).forEach((lang) => {
      const langKeys = Object.keys(MESSAGES[lang]).sort();
      expect(langKeys).toEqual(enKeys);
      for (const k of enKeys) {
        expect(typeof MESSAGES[lang][k]).toBe("string");
        expect(MESSAGES[lang][k].trim().length).toBeGreaterThan(0);
      }
    });
  });

  it("preserves technical abbreviations (F0, F2, WAPE, MASE, GraphX) in localized strings", () => {
    (["en", "te", "hi", "pa"] as SupportedLang[]).forEach((lang) => {
      expect(MESSAGES[lang]["intel.researchTitle"]).toContain("F2 vs F0+");
      expect(MESSAGES[lang]["intel.researchSubtitle"]).toContain("WAPE");
      expect(MESSAGES[lang]["intel.researchSubtitle"]).toContain("MASE");
      expect(MESSAGES[lang]["intel.graphTitle"]).toContain("GraphX");
    });
  });

  it("formats INR currency consistently", () => {
    expect(formatCurrencyINR(1234.5)).toBe("₹1,234.50");
    expect(formatCurrencyINR(0)).toBe("₹0.00");
  });

  it("translates AppShell, ErrorBanner, and ResearchDisclaimer across all 4 languages and persists selection", () => {
    localStorage.setItem("stockali_username", "retailer1");
    localStorage.setItem("stockali_role", "retailer");

    render(
      <I18nProvider>
        <AppShell title={MESSAGES.en["intel.forecastsTitle"]}>
          <ErrorBanner dark message="Test error" onRetry={() => {}} />
          <ResearchDisclaimer dark />
        </AppShell>
      </I18nProvider>
    );

    const select = screen.getByLabelText("Select language") as HTMLSelectElement;

    fireEvent.change(select, { target: { value: "te" } });
    expect(localStorage.getItem("stockali_lang")).toBe("te");
    expect(screen.getByText(MESSAGES.te["ui.retry"])).toBeTruthy();
    expect(screen.getByText(MESSAGES.te["ui.syntheticBadge"])).toBeTruthy();
    expect(screen.getByText(MESSAGES.te["app.intelligenceMode"])).toBeTruthy();

    fireEvent.change(select, { target: { value: "hi" } });
    expect(localStorage.getItem("stockali_lang")).toBe("hi");
    expect(screen.getByText(MESSAGES.hi["ui.retry"])).toBeTruthy();
    expect(screen.getByText(MESSAGES.hi["ui.syntheticBadge"])).toBeTruthy();

    fireEvent.change(select, { target: { value: "pa" } });
    expect(localStorage.getItem("stockali_lang")).toBe("pa");
    expect(screen.getByText(MESSAGES.pa["ui.retry"])).toBeTruthy();
    expect(screen.getByText(MESSAGES.pa["ui.syntheticBadge"])).toBeTruthy();
  });
});
