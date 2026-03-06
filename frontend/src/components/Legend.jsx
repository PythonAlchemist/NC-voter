import React from "react";

function rgbStr(c) {
  return `rgb(${c[0]},${c[1]},${c[2]})`;
}

export default function Legend({ config }) {
  if (!config) return null;

  const { legendLabels, legendColors } = config;

  // Build gradient from the color stops
  const gradientStops = legendColors
    .map((c, i) => {
      const pct = (i / (legendColors.length - 1)) * 100;
      return `${rgbStr(c)} ${pct}%`;
    })
    .join(", ");

  return (
    <div
      style={{
        background: "rgba(255,255,255,0.95)",
        borderRadius: 8,
        padding: 10,
        boxShadow: "0 2px 8px rgba(0,0,0,0.15)",
        minWidth: 200,
        fontSize: 12,
      }}
    >
      <div style={{ fontWeight: 600, marginBottom: 6, fontSize: 13 }}>
        {config.label}
      </div>
      <div
        style={{
          height: 12,
          borderRadius: 3,
          background: `linear-gradient(to right, ${gradientStops})`,
          border: "1px solid #ddd",
        }}
      />
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          marginTop: 3,
          color: "#666",
        }}
      >
        {legendLabels.map((label, i) => (
          <span key={i}>{label}</span>
        ))}
      </div>
    </div>
  );
}
