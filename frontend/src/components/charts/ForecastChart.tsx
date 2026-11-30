"use client";

import React from "react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { INTEL_CHART } from "@/lib/theme";

export function ForecastChart({ chartData }: { chartData: any[] }) {
  return (
    <div className="h-80 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={chartData}>
          <CartesianGrid strokeDasharray="3 3" stroke={INTEL_CHART.grid} />
          <XAxis dataKey="date" tick={{ fontSize: 11, fill: INTEL_CHART.axis }} stroke={INTEL_CHART.grid} />
          <YAxis tick={{ fontSize: 11, fill: INTEL_CHART.axis }} stroke={INTEL_CHART.grid} />
          <Tooltip contentStyle={INTEL_CHART.tooltipStyle} />
          <Legend wrapperStyle={{ color: "#cbd5e1", fontSize: "12px" }} />
          <Area
            type="monotone"
            dataKey="confidence_range"
            fill="#1e3a8a"
            fillOpacity={0.45}
            stroke="none"
            name="Residual Interval"
          />
          <Line
            type="monotone"
            dataKey="observed_sales"
            stroke="#34d399"
            strokeWidth={2}
            dot={false}
            name="Observed Sales"
          />
          <Line
            type="monotone"
            dataKey="predicted_units"
            stroke="#38bdf8"
            strokeWidth={2.5}
            name="Estimated Demand (Forecast)"
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
