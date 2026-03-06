import React from "react";

const LAYERS = [
  { id: "swing", label: "Presidential Swing" },
  { id: "registration", label: "Party Registration" },
  { id: "turnout", label: "Registered Turnout" },
  { id: "vap-turnout", label: "Eligible Pop. Turnout" },
  { id: "demographics", label: "Demographics" },
];

const DISTRICT_OVERLAYS = [
  { id: "congress", label: "Congressional" },
  { id: "state_senate", label: "State Senate" },
  { id: "state_house", label: "State House" },
  { id: "county", label: "County" },
];

const ELECTION_YEARS = [2024, 2020, 2016, 2012, 2008, 2004];

const panelStyle = {
  background: "rgba(255,255,255,0.95)",
  borderRadius: 8,
  padding: 12,
  boxShadow: "0 2px 8px rgba(0,0,0,0.15)",
  minWidth: 200,
  fontSize: 13,
};

const selectStyle = {
  width: "100%",
  padding: "4px 6px",
  fontSize: 13,
  borderRadius: 4,
  border: "1px solid #ccc",
  marginTop: 4,
};

export default function LayerSelector({ activeLayer, onLayerChange, layerParams, onParamsChange, districtOverlay, onDistrictOverlayChange, colorSchemes, activeColorScheme, onColorSchemeChange, showCityLabels, onShowCityLabelsChange }) {
  return (
    <div style={panelStyle}>
      <div style={{ fontWeight: 600, marginBottom: 8 }}>Layer</div>
      {LAYERS.map(({ id, label }) => (
        <label
          key={id}
          style={{
            display: "block",
            padding: "3px 0",
            cursor: "pointer",
            fontWeight: activeLayer === id ? 600 : 400,
          }}
        >
          <input
            type="radio"
            name="layer"
            value={id}
            checked={activeLayer === id}
            onChange={() => onLayerChange(id)}
            style={{ marginRight: 6 }}
          />
          {label}
        </label>
      ))}

      {activeLayer === "swing" && (
        <div style={{ marginTop: 10, borderTop: "1px solid #eee", paddingTop: 8 }}>
          <div style={{ fontSize: 12, color: "#666" }}>Compare years</div>
          <div style={{ display: "flex", gap: 6, marginTop: 4 }}>
            <select
              value={layerParams.year1}
              onChange={(e) =>
                onParamsChange({ ...layerParams, year1: Number(e.target.value) })
              }
              style={{ ...selectStyle, flex: 1 }}
            >
              {ELECTION_YEARS.map((y) => (
                <option key={y} value={y}>{y}</option>
              ))}
            </select>
            <span style={{ alignSelf: "center", fontSize: 12 }}>→</span>
            <select
              value={layerParams.year2}
              onChange={(e) =>
                onParamsChange({ ...layerParams, year2: Number(e.target.value) })
              }
              style={{ ...selectStyle, flex: 1 }}
            >
              {ELECTION_YEARS.map((y) => (
                <option key={y} value={y}>{y}</option>
              ))}
            </select>
          </div>
        </div>
      )}

      {(activeLayer === "turnout" || activeLayer === "vap-turnout") && (
        <div style={{ marginTop: 10, borderTop: "1px solid #eee", paddingTop: 8 }}>
          <div style={{ fontSize: 12, color: "#666" }}>Election year</div>
          <select
            value={layerParams.year}
            onChange={(e) =>
              onParamsChange({ ...layerParams, year: Number(e.target.value) })
            }
            style={selectStyle}
          >
            {ELECTION_YEARS.map((y) => (
              <option key={y} value={y}>{y}</option>
            ))}
          </select>
        </div>
      )}

      {colorSchemes && (
        <div style={{ marginTop: 10, borderTop: "1px solid #eee", paddingTop: 8 }}>
          <div style={{ fontSize: 12, color: "#666" }}>Color scheme</div>
          <select
            value={activeColorScheme || ""}
            onChange={(e) => onColorSchemeChange(e.target.value)}
            style={selectStyle}
          >
            {Object.entries(colorSchemes).map(([key, scheme]) => (
              <option key={key} value={key}>{scheme.label}</option>
            ))}
          </select>
        </div>
      )}

      <div style={{ marginTop: 10, borderTop: "1px solid #eee", paddingTop: 8 }}>
        <label style={{ display: "block", cursor: "pointer", padding: "3px 0" }}>
          <input
            type="checkbox"
            checked={showCityLabels}
            onChange={(e) => onShowCityLabelsChange(e.target.checked)}
            style={{ marginRight: 6 }}
          />
          City Names
        </label>
      </div>

      <div style={{ marginTop: 10, borderTop: "1px solid #eee", paddingTop: 8 }}>
        <div style={{ fontWeight: 600, marginBottom: 6 }}>District Boundaries</div>
        <label
          style={{
            display: "block",
            padding: "3px 0",
            cursor: "pointer",
            fontWeight: !districtOverlay ? 600 : 400,
          }}
        >
          <input
            type="radio"
            name="district"
            checked={!districtOverlay}
            onChange={() => onDistrictOverlayChange(null)}
            style={{ marginRight: 6 }}
          />
          None
        </label>
        {DISTRICT_OVERLAYS.map(({ id, label }) => (
          <label
            key={id}
            style={{
              display: "block",
              padding: "3px 0",
              cursor: "pointer",
              fontWeight: districtOverlay === id ? 600 : 400,
            }}
          >
            <input
              type="radio"
              name="district"
              checked={districtOverlay === id}
              onChange={() => onDistrictOverlayChange(id)}
              style={{ marginRight: 6 }}
            />
            {label}
          </label>
        ))}
      </div>
    </div>
  );
}
