import { useState, useEffect, useRef } from "react";

/**
 * Fetches VTD geometry once and layer data on layer/param changes,
 * then merges them into a GeoJSON FeatureCollection for Deck.gl.
 */
export function useLayerData(activeLayer, layerParams) {
  const [geojson, setGeojson] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const geometryRef = useRef(null);

  // Fetch geometry once
  useEffect(() => {
    let cancelled = false;
    fetch("/api/geometry/vtd")
      .then((r) => {
        if (!r.ok) throw new Error(`Geometry fetch failed: ${r.status}`);
        return r.json();
      })
      .then((fc) => {
        if (!cancelled) geometryRef.current = fc;
      })
      .catch((e) => {
        if (!cancelled) setError(e.message);
      });
    return () => { cancelled = true; };
  }, []);

  // Fetch layer data and merge with geometry
  useEffect(() => {
    if (!geometryRef.current && !error) {
      // Geometry still loading — retry after a short wait
      const timer = setTimeout(() => setLoading((l) => l), 200);
      return () => clearTimeout(timer);
    }

    let cancelled = false;
    setLoading(true);
    setError(null);

    const params = new URLSearchParams();
    if (activeLayer === "swing") {
      params.set("year1", layerParams.year1);
      params.set("year2", layerParams.year2);
    } else if (activeLayer === "turnout" || activeLayer === "vap-turnout") {
      params.set("year", layerParams.year);
    }

    const url = `/api/layers/${activeLayer}?${params}`;

    fetch(url)
      .then((r) => {
        if (!r.ok) throw new Error(`Layer fetch failed: ${r.status}`);
        return r.json();
      })
      .then((layerData) => {
        if (cancelled) return;

        // Build lookup by geoid
        const lookup = {};
        for (const row of layerData) {
          lookup[row.geoid] = row;
        }

        // Merge into geometry
        const fc = geometryRef.current;
        if (!fc) {
          setError("Geometry not loaded yet");
          setLoading(false);
          return;
        }

        const merged = {
          type: "FeatureCollection",
          features: fc.features.map((f) => {
            const data = lookup[f.properties.geoid] || {};
            return {
              ...f,
              properties: { ...f.properties, ...data },
            };
          }),
        };

        setGeojson(merged);
        setLoading(false);
      })
      .catch((e) => {
        if (!cancelled) {
          setError(e.message);
          setLoading(false);
        }
      });

    return () => { cancelled = true; };
  }, [activeLayer, layerParams, error]);

  return { geojson, loading, error };
}
