"use client";

import React, { useCallback, useEffect, useState } from "react";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { LocateFixed, MapPin, RefreshCw } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { getCustomerProfile, getStores, getStoresGeoJSON } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

const StoreMap = dynamic(() => import("@/components/map/StoreMap"), {
  ssr: false,
  loading: () => (
    <div className="h-[460px] w-full rounded-xl bg-slate-100 animate-pulse border border-slate-200" />
  ),
});

const CITY_PRESETS: { label: string; lat: number; lon: number }[] = [
  { label: "Bengaluru", lat: 12.9716, lon: 77.5946 },
  { label: "Hyderabad", lat: 17.3850, lon: 78.4867 },
  { label: "Chennai", lat: 13.0827, lon: 80.2707 },
  { label: "Mumbai", lat: 19.0760, lon: 72.8777 },
  { label: "New Delhi", lat: 28.6139, lon: 77.2090 },
  { label: "Pune", lat: 18.5204, lon: 73.8567 },
  { label: "Kochi", lat: 9.9312, lon: 76.2673 },
  { label: "Vijayawada", lat: 16.5062, lon: 80.6480 },
];

const STORE_TYPES = [
  { value: "", label: "All Store Types" },
  { value: "kirana", label: "Kirana" },
  { value: "supermarket", label: "Supermarket" },
  { value: "mini_supermarket", label: "Mini Supermarket" },
  { value: "general_provisions", label: "General Provisions" },
  { value: "fruit_vegetable", label: "Fruit & Vegetable" },
  { value: "dairy_bakery", label: "Dairy & Bakery" },
  { value: "convenience", label: "Convenience" },
  { value: "specialty_grocery", label: "Specialty Grocery" },
];

export default function MapPage() {
  const { t } = useI18n();
  const router = useRouter();
  const [features, setFeatures] = useState<any[]>([]);
  const [stores, setStores] = useState<any[]>([]);
  const [lat, setLat] = useState(12.9716);
  const [lon, setLon] = useState(77.5946);
  const [radiusKm, setRadiusKm] = useState(15);
  const [storeType, setStoreType] = useState("");
  const [inStockOnly, setInStockOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [geoWarning, setGeoWarning] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    const clampedRadius = Math.min(25, Math.max(2, Number(radiusKm) || 15));
    const params = {
      lat,
      lon,
      radius_km: clampedRadius,
      store_type: storeType || undefined,
      in_stock_only: inStockOnly || undefined,
    };
    try {
      const [geo, list] = await Promise.all([getStoresGeoJSON(params), getStores(params)]);
      setFeatures(geo.features || []);
      setStores(list);
    } catch {
      setError("Unable to load nearby stores. Please try again.");
    } finally {
      setLoading(false);
    }
  }, [lat, lon, radiusKm, storeType, inStockOnly]);

  useEffect(() => {
    getCustomerProfile()
      .then((prof) => {
        const r = Number(prof?.search_radius_km);
        if (Number.isFinite(r) && r >= 2 && r <= 25) {
          setRadiusKm(r);
        }
      })
      .catch(() => {
        // Anonymous or non-customer session uses default 15 km
      });
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  function handleUseMyLocation() {
    setGeoWarning(null);
    if (!navigator?.geolocation) {
      setGeoWarning("Browser location is unavailable. Please choose a city below.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLat(Number(pos.coords.latitude.toFixed(6)));
        setLon(Number(pos.coords.longitude.toFixed(6)));
      },
      () => {
        setGeoWarning("Location permission was denied. Showing stores for the selected city.");
      },
      { timeout: 8000 }
    );
  }

  return (
    <AppShell
      title={t("map.title")}
      subtitle={t("map.subtitle")}
    >
      <div className="bg-white p-4 rounded-xl border border-slate-200 space-y-3 text-sm">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-semibold text-slate-700 flex items-center gap-1">
            <MapPin className="w-4 h-4 text-blue-600" /> {t("map.chooseCity")}
          </span>
          {CITY_PRESETS.map((c) => (
            <button
              key={c.label}
              type="button"
              onClick={() => {
                setGeoWarning(null);
                setLat(c.lat);
                setLon(c.lon);
              }}
              className="px-2.5 py-1 rounded-full border border-slate-200 hover:bg-blue-50 hover:border-blue-300 text-slate-700"
            >
              {c.label}
            </button>
          ))}
          <button
            type="button"
            onClick={handleUseMyLocation}
            className="ml-auto px-2.5 py-1 rounded border border-blue-200 bg-blue-50 text-blue-700 font-medium flex items-center gap-1"
          >
            <LocateFixed className="w-3.5 h-3.5" /> Use My Location
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-1">
            Lat
            <input
              type="number"
              step="0.001"
              value={lat}
              onChange={(e) => setLat(Number(e.target.value))}
              className="w-24 px-2 py-1 border rounded"
            />
          </label>
          <label className="flex items-center gap-1">
            Lon
            <input
              type="number"
              step="0.001"
              value={lon}
              onChange={(e) => setLon(Number(e.target.value))}
              className="w-24 px-2 py-1 border rounded"
            />
          </label>
          <label className="flex items-center gap-2">
            <span>Radius: <strong className="text-blue-700">{radiusKm} km</strong></span>
            <input
              type="range"
              min={2}
              max={25}
              step={1}
              value={radiusKm}
              onChange={(e) => setRadiusKm(Number(e.target.value))}
              className="w-32 accent-blue-600"
              aria-label="Search radius in kilometres"
            />
          </label>
          <select
            value={storeType}
            onChange={(e) => setStoreType(e.target.value)}
            className="px-2 py-1 border rounded bg-white"
            aria-label="Filter by store category"
          >
            {STORE_TYPES.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={inStockOnly}
              onChange={(e) => setInStockOnly(e.target.checked)}
            />
            In-stock only
          </label>
          <button
            onClick={load}
            className="px-3 py-1.5 rounded bg-blue-600 text-white font-medium flex items-center gap-1"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Search ({stores.length})
          </button>
        </div>
      </div>

      {geoWarning && (
        <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-xs">
          {geoWarning}
        </div>
      )}

      {error && (
        <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center justify-between">
          <span>{error}</span>
          <button onClick={load} className="underline font-semibold">Retry</button>
        </div>
      )}

      <StoreMap
        features={features}
        center={[lat, lon]}
        radiusKm={radiusKm}
        onSelectStore={(id) => router.push(`/stores/${id}`)}
      />

      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {loading ? (
          <div className="h-24 bg-slate-200 rounded-xl animate-pulse col-span-3" />
        ) : stores.length === 0 ? (
          <div className="col-span-3 bg-white p-6 rounded-xl border border-slate-200 text-center text-sm text-slate-600">
            No active synthetic stores found within {radiusKm} km of ({lat.toFixed(3)}, {lon.toFixed(3)}). Try increasing the radius up to 25 km or selecting another Indian city preset.
          </div>
        ) : (
          stores.map((s) => (
            <div
              key={s.id}
              className="bg-white p-4 rounded-xl border border-slate-200 space-y-1.5"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-slate-900">{s.name}</span>
                {s.distance_km !== null && (
                  <span className="text-xs font-mono text-blue-600 shrink-0">{s.distance_km} km</span>
                )}
              </div>
              <div className="text-xs text-slate-500">
                {s.address} · {s.region}
              </div>
              <div className="text-[11px] text-slate-500 capitalize">
                {(s.store_type || "kirana").replace("_", " ")} · {s.operating_hours || "08:00-22:00"}
              </div>
              <div className="flex items-center justify-between pt-2 text-xs">
                <span className="text-[10px] text-amber-700">[SYNTHETIC]</span>
                <button
                  onClick={() => router.push(`/stores/${s.id}`)}
                  className="text-blue-600 hover:underline font-medium"
                >
                  Open Storefront →
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </AppShell>
  );
}
