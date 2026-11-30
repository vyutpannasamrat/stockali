"use client";

import React, { useEffect } from "react";
import { MapContainer, TileLayer, CircleMarker, Popup } from "react-leaflet";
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
    address: string;
    total_skus: number;
    stockout_count: number;
    low_stock_count: number;
    data_note?: string;
  };
}

export default function StoreMap({
  features,
  center = [12.9716, 77.5946],
  onSelectStore,
}: {
  features: GeoFeature[];
  center?: [number, number];
  onSelectStore?: (storeId: string) => void;
}) {
  useEffect(() => {
    // Ensure Leaflet CSS is applied cleanly in browser
  }, []);

  return (
    <div className="h-[460px] w-full rounded-xl overflow-hidden border border-slate-200 z-0 relative">
      <MapContainer center={center} zoom={12} className="h-full w-full">
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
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
              radius={12}
              pathOptions={{ color, fillColor: color, fillOpacity: 0.7 }}
            >
              <Popup>
                <div className="space-y-1 text-xs min-w-[180px]">
                  <div className="font-bold text-slate-900 text-sm">{p.name}</div>
                  <div className="text-slate-500">{p.address} ({p.region})</div>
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
