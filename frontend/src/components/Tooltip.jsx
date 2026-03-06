import React from "react";
import { LAYER_CONFIGS } from "../utils/colorScales";

export default function Tooltip({ info, activeLayer }) {
  if (!info) return null;

  const { x, y, properties } = info;
  const config = LAYER_CONFIGS[activeLayer];

  return (
    <div
      style={{
        position: "absolute",
        left: x + 12,
        top: y + 12,
        background: "rgba(255,255,255,0.96)",
        borderRadius: 6,
        padding: "8px 12px",
        boxShadow: "0 2px 10px rgba(0,0,0,0.2)",
        pointerEvents: "none",
        zIndex: 10,
        fontSize: 13,
        maxWidth: 260,
      }}
    >
      <div style={{ fontWeight: 600, marginBottom: 4 }}>
        {properties.name || properties.geoid}
      </div>
      {properties.geoid && (
        <div style={{ fontSize: 11, color: "#888", marginBottom: 4 }}>
          {properties.geoid}
        </div>
      )}
      {config?.tooltipFields?.map(({ key, label, fmt }) => {
        const val = properties[key];
        if (val == null) return null;
        return (
          <div
            key={key}
            style={{
              display: "flex",
              justifyContent: "space-between",
              gap: 12,
              padding: "1px 0",
            }}
          >
            <span style={{ color: "#666" }}>{label}</span>
            <span style={{ fontWeight: 500 }}>{fmt(val)}</span>
          </div>
        );
      })}
    </div>
  );
}
