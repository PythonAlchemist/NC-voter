import React, { useState } from "react";
import Map from "./components/Map";
import LayerSelector from "./components/LayerSelector";
import Legend from "./components/Legend";
import Tooltip from "./components/Tooltip";
import { useLayerData } from "./hooks/useLayerData";
import { LAYER_CONFIGS } from "./utils/colorScales";

const INITIAL_LAYER = "swing";

export default function App() {
  const [activeLayer, setActiveLayer] = useState(INITIAL_LAYER);
  const [layerParams, setLayerParams] = useState({ year1: 2020, year2: 2024, year: 2024 });
  const [hoverInfo, setHoverInfo] = useState(null);
  const [districtOverlay, setDistrictOverlay] = useState(null);
  const [colorScheme, setColorScheme] = useState(null);
  const [showCityLabels, setShowCityLabels] = useState(false);

  const { geojson, loading, error } = useLayerData(activeLayer, layerParams);

  const baseConfig = LAYER_CONFIGS[activeLayer];
  const schemes = baseConfig?.colorSchemes;
  const activeScheme = colorScheme && schemes?.[colorScheme] ? colorScheme : baseConfig?.defaultColorScheme;
  const config = schemes && activeScheme
    ? {
        ...baseConfig,
        getColor: schemes[activeScheme].getColor,
        legendColors: schemes[activeScheme].legendColors,
        ...(schemes[activeScheme].legendLabels && { legendLabels: schemes[activeScheme].legendLabels }),
      }
    : baseConfig;

  return (
    <div style={{ width: "100%", height: "100%", position: "relative" }}>
      <Map
        geojson={geojson}
        activeLayer={activeLayer}
        config={config}
        onHover={setHoverInfo}
        districtOverlay={districtOverlay}
        showCityLabels={showCityLabels}
      />

      <div
        style={{
          position: "absolute",
          top: 12,
          left: 12,
          zIndex: 1,
          display: "flex",
          flexDirection: "column",
          gap: 8,
        }}
      >
        <LayerSelector
          activeLayer={activeLayer}
          onLayerChange={setActiveLayer}
          layerParams={layerParams}
          onParamsChange={setLayerParams}
          districtOverlay={districtOverlay}
          onDistrictOverlayChange={setDistrictOverlay}
          colorSchemes={schemes}
          activeColorScheme={activeScheme}
          onColorSchemeChange={setColorScheme}
          showCityLabels={showCityLabels}
          onShowCityLabelsChange={setShowCityLabels}
        />
        <Legend config={config} />
      </div>

      {loading && (
        <div
          style={{
            position: "absolute",
            top: "50%",
            left: "50%",
            transform: "translate(-50%, -50%)",
            background: "rgba(255,255,255,0.9)",
            padding: "16px 24px",
            borderRadius: 8,
            fontSize: 14,
            zIndex: 2,
          }}
        >
          Loading {config?.label || activeLayer}...
        </div>
      )}

      {error && (
        <div
          style={{
            position: "absolute",
            bottom: 12,
            left: 12,
            background: "#fee",
            color: "#c00",
            padding: "8px 12px",
            borderRadius: 6,
            fontSize: 13,
            zIndex: 2,
          }}
        >
          Error: {error}
        </div>
      )}

      {hoverInfo && <Tooltip info={hoverInfo} activeLayer={activeLayer} />}
    </div>
  );
}
