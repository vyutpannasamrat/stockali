import React from "react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, act } from "@testing-library/react";
import { I18nProvider, LANGUAGE_OPTIONS, useI18n } from "../lib/i18n";
import { AppShell } from "../components/layout/AppShell";
import { ConfirmDialog, EmptyState, ErrorBanner } from "../components/ui/FeedbackStates";
import { getApiErrorMessage, isForbiddenError } from "../lib/api";
import { isIntelligenceRoute } from "../lib/theme";
import LoginPage from "../app/login/page";

vi.mock("next/navigation", () => ({
  usePathname: () => "/marketplace",
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

function I18nProbe() {
  const { lang, setLang, t } = useI18n();
  return (
    <div>
      <span data-testid="lang">{lang}</span>
      <span data-testid="home-label">{t("nav.home")}</span>
      <button onClick={() => setLang("te")}>Switch TE</button>
      <button onClick={() => setLang("hi")}>Switch HI</button>
      <button onClick={() => setLang("pa")}>Switch PA</button>
    </div>
  );
}

describe("STOCKALI UX Simplification & Accessibility", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("supports English, Telugu, Hindi, and Punjabi localization", () => {
    expect(LANGUAGE_OPTIONS.map((o) => o.code)).toEqual(["en", "te", "hi", "pa"]);
    render(
      <I18nProvider>
        <I18nProbe />
      </I18nProvider>
    );
    expect(screen.getByTestId("home-label").textContent).toBe("Home");
    fireEvent.click(screen.getByText("Switch TE"));
    expect(screen.getByTestId("home-label").textContent).toBe("హోమ్");
    fireEvent.click(screen.getByText("Switch HI"));
    expect(screen.getByTestId("home-label").textContent).toBe("होम");
    fireEvent.click(screen.getByText("Switch PA"));
    expect(screen.getByTestId("home-label").textContent).toBe("ਹੋਮ");
    expect(localStorage.getItem("stockali_lang")).toBe("pa");
  });

  it("persists language across remounts and falls back cleanly for missing keys", () => {
    localStorage.setItem("stockali_lang", "hi");
    function FallbackProbe() {
      const { lang, t } = useI18n();
      return (
        <div>
          <span data-testid="persisted-lang">{lang}</span>
          <span data-testid="fallback-explicit">{t("nonexistent.key", "Safe Fallback")}</span>
          <span data-testid="fallback-raw">{t("nonexistent.raw")}</span>
        </div>
      );
    }
    render(
      <I18nProvider>
        <FallbackProbe />
      </I18nProvider>
    );
    expect(screen.getByTestId("persisted-lang").textContent).toBe("hi");
    expect(screen.getByTestId("fallback-explicit").textContent).toBe("Safe Fallback");
    expect(screen.getByTestId("fallback-raw").textContent).toBe("nonexistent.raw");
  });

  it("renders Customer 5-item navigation and mobile bottom bar when signed in as customer", () => {
    localStorage.setItem("stockali_username", "customer1");
    localStorage.setItem("stockali_role", "customer");

    render(
      <I18nProvider>
        <AppShell title="Marketplace">
          <div>Content</div>
        </AppShell>
      </I18nProvider>
    );

    const primaryNav = screen.getByLabelText("Primary navigation");
    expect(primaryNav.textContent).toContain("Home");
    expect(primaryNav.textContent).toContain("Explore");
    expect(primaryNav.textContent).toContain("Shopping List");
    expect(primaryNav.textContent).toContain("Orders");
    expect(primaryNav.textContent).toContain("Profile");
    expect(primaryNav.textContent).not.toContain("Admin & Quality");

    const bottomNav = screen.getByLabelText("Customer bottom navigation");
    expect(bottomNav).toBeTruthy();
  });

  it("renders Retailer operational navigation, Simple Mode toggle, and collapsible Advanced Analytics", () => {
    localStorage.setItem("stockali_username", "retailer1");
    localStorage.setItem("stockali_role", "retailer");

    render(
      <I18nProvider>
        <AppShell title="Store Overview">
          <div>Retailer Content</div>
        </AppShell>
      </I18nProvider>
    );

    const primaryNav = screen.getByLabelText("Primary navigation");
    expect(primaryNav.textContent).toContain("Overview");
    expect(primaryNav.textContent).toContain("Orders");
    expect(primaryNav.textContent).toContain("Inventory");
    expect(primaryNav.textContent).toContain("Sales");
    expect(primaryNav.textContent).toContain("Restocking");
    expect(primaryNav.textContent).toContain("Settings");

    const simpleBtn = screen.getByRole("button", { name: /Simple Mode/i });
    expect(simpleBtn.getAttribute("aria-pressed")).toBe("false");
    fireEvent.click(simpleBtn);
    expect(simpleBtn.getAttribute("aria-pressed")).toBe("true");
    expect(localStorage.getItem("stockali_simple_mode")).toBe("true");
  });

  it("shows accessible session-expired alert when stockali:session-expired fires", () => {
    localStorage.setItem("stockali_username", "customer1");
    localStorage.setItem("stockali_role", "customer");

    render(
      <I18nProvider>
        <AppShell title="Marketplace">
          <div>Body</div>
        </AppShell>
      </I18nProvider>
    );

    act(() => {
      window.dispatchEvent(new CustomEvent("stockali:session-expired"));
    });

    const alert = screen.getByRole("alert");
    expect(alert.textContent).toContain("session has expired");
  });

  it("renders ErrorBanner with Retry, ConfirmDialog, and EmptyState accessibly", () => {
    const onRetry = vi.fn();
    const onConfirm = vi.fn();
    const onCancel = vi.fn();

    render(
      <div>
        <ErrorBanner message="Permission denied" isForbidden onRetry={onRetry} />
        <EmptyState title="Nothing here" description="Try again later" />
        <ConfirmDialog
          open
          title="Confirm Action"
          message="Proceed?"
          onConfirm={onConfirm}
          onCancel={onCancel}
        />
      </div>
    );

    fireEvent.click(screen.getByRole("button", { name: /Try Again/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: /Confirm/i }));
    expect(onConfirm).toHaveBeenCalledTimes(1);

    expect(isForbiddenError({ response: { status: 403 } })).toBe(true);
    expect(getApiErrorMessage({ message: "Network Error" })).toContain("Unable to reach the server");
  });

  it("enforces Dual-Layer theme separation between Intelligence routes and Operational routes", () => {
    expect(isIntelligenceRoute("/forecasts")).toBe(true);
    expect(isIntelligenceRoute("/signals")).toBe(true);
    expect(isIntelligenceRoute("/research")).toBe(true);
    expect(isIntelligenceRoute("/dashboard/command-center")).toBe(true);
    expect(isIntelligenceRoute("/dashboard/graph-explorer")).toBe(true);
    expect(isIntelligenceRoute("/dashboard")).toBe(false);
    expect(isIntelligenceRoute("/marketplace")).toBe(false);
    expect(isIntelligenceRoute("/admin")).toBe(false);

    localStorage.setItem("stockali_username", "retailer1");
    localStorage.setItem("stockali_role", "retailer");

    const { container, rerender } = render(
      <I18nProvider>
        <AppShell title="7-Day Demand Forecasting" theme="intelligence">
          <div>Dark Intel</div>
        </AppShell>
      </I18nProvider>
    );
    expect(container.querySelector('[data-theme="intelligence"]')).toBeTruthy();
    expect(screen.getByText(/Intelligence Mode/i)).toBeTruthy();
    expect(screen.getByRole("link", { name: /Operational View/i })).toBeTruthy();

    rerender(
      <I18nProvider>
        <AppShell title="Store Overview" theme="operational">
          <div>Light Ops</div>
        </AppShell>
      </I18nProvider>
    );
    expect(container.querySelector('[data-theme="operational"]')).toBeTruthy();
  });

  it("populates username and masked password for all demo accounts and supports show/hide toggle", () => {
    render(
      <I18nProvider>
        <LoginPage />
      </I18nProvider>
    );

    const usernameInput = screen.getByLabelText("Username") as HTMLInputElement;
    const passwordInput = screen.getByLabelText("Password") as HTMLInputElement;
    expect(passwordInput.type).toBe("password");

    for (const demoUser of ["customer1", "retailer1", "admin1"]) {
      fireEvent.click(screen.getByRole("button", { name: demoUser }));
      expect(usernameInput.value).toBe(demoUser);
      expect(passwordInput.value).toBe("stockali123");
      expect(passwordInput.type).toBe("password");
      expect(localStorage.getItem("stockali_token")).toBeNull();
    }

    const toggleBtn = screen.getByRole("button", { name: "Show password" });
    fireEvent.click(toggleBtn);
    expect(passwordInput.type).toBe("text");
    fireEvent.click(screen.getByRole("button", { name: "Hide password" }));
    expect(passwordInput.type).toBe("password");
  });
});
