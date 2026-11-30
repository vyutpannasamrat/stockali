"use client";

import React, { useEffect } from "react";
import { MapContainer, TileLayer, Circle, CircleMarker, Popup, useMap } from "react-leaflet";
import "leaflet/dist/leaflet.css";

export interface GeoFeature {
  type: "Feature";
  geometry: {
    type: "Point";
    coordinates: [number, number]; // [lon, lat]
  };
  properties: {
    id: string;
    name: string;
    region: string;
    store_type?: string;
    address: string;
    operating_hours?: string;
    distance_km?: number | null;
    total_skus: number;
    stockout_count: number;
    low_stock_count: number;
    data_note?: string;
  };
}

function RecenterMap({ center }: { center: [number, number] }) {
  const map = useMap();
  useEffect(() => {
    map.setView(center, map.getZoom(), { animate: true });
  }, [center[0], center[1], map]);
  return null;
}

export default function StoreMap({
  features,
  center = [12.9716, 77.5946],
  radiusKm = 15,
  onSelectStore,
}: {
  features: GeoFeature[];
  center?: [number, number];
  radiusKm?: number;
  onSelectStore?: (storeId: string) => void;
}) {
  return (
    <div className="h-[460px] w-full rounded-xl overflow-hidden border border-slate-200 z-0 relative">
      <MapContainer center={center} zoom={12} className="h-full w-full">
        <RecenterMap center={center} />
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <Circle
          center={center}
          radius={radiusKm * 1000}
          pathOptions={{ color: "#2563eb", fillColor: "#3b82f6", fillOpacity: 0.06, weight: 1.5, dashArray: "6 4" }}
        />
        <CircleMarker
          center={center}
          radius={8}
          pathOptions={{ color: "#1d4ed8", fillColor: "#2563eb", fillOpacity: 0.95 }}
        >
          <Popup>
            <div className="text-xs font-semibold text-blue-900">
              Your Search Location ({radiusKm} km radius)
            </div>
          </Popup>
        </CircleMarker>
        {features
          .filter(
            (f) =>
              Array.isArray(f?.geometry?.coordinates) &&
              Number.isFinite(f.geometry.coordinates[0]) &&
              Number.isFinite(f.geometry.coordinates[1])
          )
          .map((f) => {
            const [lon, lat] = f.geometry.coordinates;
            const p = f.properties;
            const color =
              p.stockout_count >= 4 ? "#dc2626" : p.low_stock_count >= 4 ? "#d97706" : "#16a34a";
            return (
              <CircleMarker
                key={p.id}
                center={[lat, lon]}
                radius={10}
                pathOptions={{ color, fillColor: color, fillOpacity: 0.75 }}
              >
                <Popup>
                  <div className="space-y-1 text-xs min-w-[190px]">
                    <div className="font-bold text-slate-900 text-sm">{p.name}</div>
                    <div className="text-slate-500">
                      {p.address} ({p.region})
                    </div>
                    <div className="flex items-center gap-2 text-[11px] text-slate-600">
                      {p.store_type && <span className="capitalize font-medium">{p.store_type.replace("_", " ")}</span>}
                      {p.distance_km !== null && p.distance_km !== undefined && (
                        <span className="font-mono text-blue-700 font-semibold">{p.distance_km} km</span>
                      )}
                    </div>
                    <div className="pt-1 flex gap-2">
                      <span className="text-red-600 font-semibold">OOS: {p.stockout_count}</span>
                      <span className="text-amber-600 font-semibold">Low: {p.low_stock_count}</span>
                      <span className="text-slate-600">SKUs: {p.total_skus}</span>
                    </div>
                    <div className="text-[10px] text-amber-700">[SYNTHETIC] Demo coordinates</div>
                    {onSelectStore && (
                      <button
                        onClick={() => onSelectStore(p.id)}
                        className="mt-1 text-blue-600 underline font-medium"
                      >
                        Inspect Store Inventory →
                      </button>
                    )}
                  </div>
                </Popup>
              </CircleMarker>
            );
          })}
      </MapContainer>
    </div>
  );
}
