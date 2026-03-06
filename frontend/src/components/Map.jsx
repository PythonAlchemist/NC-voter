import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { DeckGL } from "@deck.gl/react";
import { GeoJsonLayer } from "@deck.gl/layers";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";

const INITIAL_VIEW_STATE = {
  longitude: -79.5,
  latitude: 35.5,
  zoom: 7,
  pitch: 0,
  bearing: 0,
};

const BASEMAP_STYLE =
  "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json";

export default function MapComponent({ geojson, activeLayer, config, onHover, districtOverlay, showCityLabels }) {
  const mapContainerRef = useRef(null);
  const mapRef = useRef(null);
  const deckRef = useRef(null);
  const [districtGeojson, setDistrictGeojson] = useState(null);
  const districtCacheRef = useRef({});
  const labelLayerIdsRef = useRef([]);
  const mapReadyRef = useRef(false);

  // Initialize MapLibre basemap — placed ABOVE Deck.gl with pointer-events:none
  // so labels render on top but don't block interaction
  useEffect(() => {
    if (mapRef.current || !mapContainerRef.current) return;

    const map = new maplibregl.Map({
      container: mapContainerRef.current,
      style: BASEMAP_STYLE,
      center: [INITIAL_VIEW_STATE.longitude, INITIAL_VIEW_STATE.latitude],
      zoom: INITIAL_VIEW_STATE.zoom,
      interactive: false,
      attributionControl: false,
    });

    map.on("style.load", () => {
      // Identify all label/symbol layers and hide non-label layers
      const layers = map.getStyle().layers;
      const labelIds = [];
      for (const layer of layers) {
        if (layer.type === "symbol") {
          labelIds.push(layer.id);
          // Bold white halo for contrast over choropleth
          map.setPaintProperty(layer.id, "text-color", "#000000");
          map.setPaintProperty(layer.id, "text-halo-color", "#ffffff");
          map.setPaintProperty(layer.id, "text-halo-width", 2);
          // Start hidden
          map.setLayoutProperty(layer.id, "visibility", "none");
        } else {
          map.setLayoutProperty(layer.id, "visibility", "none");
        }
      }
      labelLayerIdsRef.current = labelIds;
      mapReadyRef.current = true;
    });

    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      mapReadyRef.current = false;
    };
  }, []);

  // Toggle label visibility when showCityLabels changes
  useEffect(() => {
    if (!mapReadyRef.current || !mapRef.current) return;
    const vis = showCityLabels ? "visible" : "none";
    for (const id of labelLayerIdsRef.current) {
      mapRef.current.setLayoutProperty(id, "visibility", vis);
    }
  }, [showCityLabels]);

  // Fetch district boundary geometry on overlay change
  useEffect(() => {
    if (!districtOverlay) {
      setDistrictGeojson(null);
      return;
    }
    if (districtCacheRef.current[districtOverlay]) {
      setDistrictGeojson(districtCacheRef.current[districtOverlay]);
      return;
    }
    fetch(`/api/geometry/districts/${districtOverlay}`)
      .then((r) => r.json())
      .then((fc) => {
        districtCacheRef.current[districtOverlay] = fc;
        setDistrictGeojson(fc);
      })
      .catch(() => setDistrictGeojson(null));
  }, [districtOverlay]);

  const handleHover = useCallback(
    (info) => {
      if (info.object) {
        onHover({
          x: info.x,
          y: info.y,
          properties: info.object.properties,
        });
      } else {
        onHover(null);
      }
    },
    [onHover]
  );

  const layers = useMemo(() => {
    if (!geojson || !config) return [];
    const result = [
      new GeoJsonLayer({
        id: `vtd-${activeLayer}`,
        data: geojson,
        filled: true,
        stroked: true,
        pickable: true,
        getFillColor: (f) => config.getColor(f.properties),
        getLineColor: [100, 100, 100, 80],
        getLineWidth: 1,
        lineWidthMinPixels: 0.5,
        onHover: handleHover,
        updateTriggers: {
          getFillColor: [activeLayer, config],
        },
      }),
    ];

    if (districtGeojson && districtOverlay) {
      result.push(
        new GeoJsonLayer({
          id: `district-${districtOverlay}`,
          data: districtGeojson,
          filled: false,
          stroked: true,
          pickable: false,
          getLineColor: [20, 20, 20, 220],
          getLineWidth: 2,
          lineWidthMinPixels: 1.5,
        })
      );
    }

    return result;
  }, [geojson, activeLayer, config, handleHover, districtGeojson, districtOverlay]);

  // Sync Deck.gl view state to MapLibre
  const onViewStateChange = useCallback(({ viewState }) => {
    if (mapRef.current) {
      mapRef.current.jumpTo({
        center: [viewState.longitude, viewState.latitude],
        zoom: viewState.zoom,
        bearing: viewState.bearing,
        pitch: viewState.pitch,
      });
    }
  }, []);

  return (
    <div style={{ position: "relative", width: "100%", height: "100%" }}>
      {/* Deck.gl with choropleth + district overlays */}
      <DeckGL
        ref={deckRef}
        initialViewState={INITIAL_VIEW_STATE}
        controller={true}
        layers={layers}
        onViewStateChange={onViewStateChange}
        style={{ position: "absolute", top: 0, left: 0, width: "100%", height: "100%" }}
      />
      {/* MapLibre labels-only overlay on top of Deck.gl */}
      <div
        ref={mapContainerRef}
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          width: "100%",
          height: "100%",
          pointerEvents: "none",
        }}
      />
    </div>
  );
}
