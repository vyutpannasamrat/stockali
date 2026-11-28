import { describe, it, expect } from "vitest";

describe("STOCKALI Frontend - Smoke Tests", () => {
  it("should import utility functions without error", async () => {
    const { cn } = await import("../lib/utils");
    expect(cn("a", "b")).toBe("a b");
  });

  it("should have NEXT_PUBLIC_API_URL defined or fallback to localhost", () => {
    const url = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    expect(url).toContain("http");
  });
});
