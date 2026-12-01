"use client";

import React, { useEffect, useRef } from "react";
import L from "leaflet";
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
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    // Clear any stale Leaflet instance id before initializing (React 19 StrictMode safe)
    if ((el as any)._leaflet_id) {
      delete (el as any)._leaflet_id;
    }

    const map = L.map(el, {
      center,
      zoom: 12,
    });

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).addTo(map);

    const group = L.layerGroup().addTo(map);
    mapRef.current = map;
    layerGroupRef.current = group;

    return () => {
      group.clearLayers();
      map.remove();
      mapRef.current = null;
      layerGroupRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const group = layerGroupRef.current;
    if (!map || !group) return;

    map.setView(center, map.getZoom(), { animate: true });
    group.clearLayers();

    L.circle(center, {
      radius: radiusKm * 1000,
      color: "#2563eb",
      fillColor: "#3b82f6",
      fillOpacity: 0.06,
      weight: 1.5,
      dashArray: "6 4",
    }).addTo(group);

    L.circleMarker(center, {
      radius: 8,
      color: "#1d4ed8",
      fillColor: "#2563eb",
      fillOpacity: 0.95,
    })
      .bindPopup(`<div class="text-xs font-semibold text-blue-900">Your Search Location (${radiusKm} km radius)</div>`)
      .addTo(group);

    for (const f of features) {
      if (
        !Array.isArray(f?.geometry?.coordinates) ||
        !Number.isFinite(f.geometry.coordinates[0]) ||
        !Number.isFinite(f.geometry.coordinates[1])
      ) {
        continue;
      }
      const [lon, lat] = f.geometry.coordinates;
      const p = f.properties;
      const color =
        p.stockout_count >= 4 ? "#dc2626" : p.low_stock_count >= 4 ? "#d97706" : "#16a34a";

      const marker = L.circleMarker([lat, lon], {
        radius: 10,
        color,
        fillColor: color,
        fillOpacity: 0.75,
      });

      const esc = (s: unknown) =>
        String(s ?? "")
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;");

      const popupHtml = `
        <div style="min-width:190px;font-size:12px;line-height:1.4">
          <div style="font-weight:700;color:#0f172a;font-size:13px">${esc(p.name)}</div>
          <div style="color:#64748b">${esc(p.address)} (${esc(p.region)})</div>
          <div style="color:#475569;font-size:11px;margin-top:2px">
            ${p.store_type ? esc(p.store_type.replace("_", " ")) : ""}
            ${p.distance_km != null ? ` · <strong style="color:#1d4ed8">${esc(p.distance_km)} km</strong>` : ""}
          </div>
          ${p.operating_hours ? `<div style="color:#64748b;font-size:11px">Hours: ${esc(p.operating_hours)}</div>` : ""}
          <div style="margin-top:4px;font-size:11px">
            SKUs: <strong>${esc(p.total_skus)}</strong> · Stockouts: <strong style="color:#dc2626">${esc(p.stockout_count)}</strong>
          </div>
        </div>
      `;
      marker.bindPopup(popupHtml);
      if (onSelectStore) {
        marker.on("click", () => onSelectStore(p.id));
      }
      marker.addTo(group);
    }
  }, [features, center, radiusKm, onSelectStore]);

  return (
    <div className="h-[460px] w-full rounded-xl overflow-hidden border border-slate-200 z-0 relative">
      <div ref={containerRef} className="h-full w-full" />
    </div>
  );
}
