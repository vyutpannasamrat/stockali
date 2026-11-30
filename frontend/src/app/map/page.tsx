"use client";

import React, { useEffect, useState } from "react";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { MapPin } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { getStores, getStoresGeoJSON } from "@/lib/api";

const StoreMap = dynamic(() => import("@/components/map/StoreMap"), { ssr: false });

export default function MapPage() {
  const router = useRouter();
  const [features, setFeatures] = useState<any[]>([]);
  const [stores, setStores] = useState<any[]>([]);
  const [lat, setLat] = useState(12.9716);
  const [lon, setLon] = useState(77.5946);
  const [radiusKm, setRadiusKm] = useState(25);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [geo, list] = await Promise.all([
        getStoresGeoJSON(),
        getStores({ lat, lon, radius_km: radiusKm }),
      ]);
      setFeatures(geo.features || []);
      setStores(list);
    } catch {
      setError("Unable to load store locations. Please retry.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  return (
    <AppShell
      title="Geospatial Store Discovery"
      subtitle="PostGIS spatial radius filtering & Leaflet inventory risk map"
    >
      <div className="bg-white p-4 rounded-xl border border-slate-200 flex flex-wrap items-center gap-3 text-xs">
        <span className="font-semibold text-slate-700 flex items-center gap-1">
          <MapPin className="w-4 h-4 text-blue-600" /> Search Origin:
        </span>
        <label className="flex items-center gap-1">
          Lat
          <input
            type="number"
            step="0.01"
            value={lat}
            onChange={(e) => setLat(Number(e.target.value))}
            className="w-24 px-2 py-1 border rounded"
          />
        </label>
        <label className="flex items-center gap-1">
          Lon
          <input
            type="number"
            step="0.01"
            value={lon}
            onChange={(e) => setLon(Number(e.target.value))}
            className="w-24 px-2 py-1 border rounded"
          />
        </label>
        <label className="flex items-center gap-1">
          Radius (km)
          <input
            type="number"
            min="1"
            max="200"
            value={radiusKm}
            onChange={(e) => setRadiusKm(Number(e.target.value))}
            className="w-20 px-2 py-1 border rounded"
          />
        </label>
        <button
          onClick={load}
          className="px-3 py-1.5 rounded bg-blue-600 text-white font-medium"
        >
          Filter via PostGIS
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center justify-between">
          <span>{error}</span>
          <button onClick={load} className="underline font-semibold">Retry</button>
        </div>
      )}

      <StoreMap
        features={features}
        center={[lat, lon]}
        onSelectStore={(id) => router.push(`/stores/${id}`)}
      />

      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {loading ? (
          <div className="h-24 bg-slate-200 rounded-xl animate-pulse col-span-3" />
        ) : (
          stores.map((s) => (
            <div
              key={s.id}
              className="bg-white p-4 rounded-xl border border-slate-200 space-y-1.5"
            >
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-900">{s.name}</span>
                {s.distance_km !== null && (
                  <span className="text-xs font-mono text-blue-600">{s.distance_km} km</span>
                )}
              </div>
              <div className="text-xs text-slate-500">
                {s.address} · {s.region}
              </div>
              <div className="text-[11px] font-mono text-slate-400">
                ({s.latitude.toFixed(4)}, {s.longitude.toFixed(4)})
              </div>
            </div>
          ))
        )}
      </div>
    </AppShell>
  );
}
