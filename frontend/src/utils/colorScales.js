/**
 * Color scale utilities for map layers.
 *
 * All color functions return [r, g, b, a] arrays for Deck.gl.
 */

function lerp(a, b, t) {
  return a + (b - a) * t;
}

function lerpColor(c1, c2, t) {
  return [
    Math.round(lerp(c1[0], c2[0], t)),
    Math.round(lerp(c1[1], c2[1], t)),
    Math.round(lerp(c1[2], c2[2], t)),
    255,
  ];
}

/** Diverging: Blue ↔ White ↔ Red. value in [-range, +range]. */
function divergingBlueRed(value, range = 20) {
  if (value == null) return [200, 200, 200, 160];
  const t = Math.max(-1, Math.min(1, value / range));
  const blue = [30, 80, 220];
  const white = [255, 255, 255];
  const red = [220, 50, 30];
  if (t < 0) return lerpColor(blue, white, 1 + t);
  return lerpColor(white, red, t);
}

/** Diverging: Blue ↔ Purple ↔ Red based on (rep_pct - dem_pct). */
function divergingParty(repPct, demPct) {
  if (repPct == null || demPct == null) return [200, 200, 200, 160];
  const margin = repPct - demPct;
  const t = Math.max(-1, Math.min(1, margin / 60));
  const blue = [30, 80, 220];
  const purple = [160, 100, 180];
  const red = [220, 50, 30];
  if (t < 0) return lerpColor(blue, purple, 1 + t);
  return lerpColor(purple, red, t);
}

/** Diverging: Blue ↔ White ↔ Red based on (rep_pct - dem_pct). */
function divergingPartyBWR(repPct, demPct) {
  if (repPct == null || demPct == null) return [200, 200, 200, 160];
  const margin = repPct - demPct;
  const t = Math.max(-1, Math.min(1, margin / 60));
  const blue = [30, 80, 220];
  const white = [255, 255, 255];
  const red = [220, 50, 30];
  if (t < 0) return lerpColor(blue, white, 1 + t);
  return lerpColor(white, red, t);
}

/** Sequential: light yellow → dark green. value in [0, max]. */
function sequentialGreen(value, max = 100) {
  if (value == null) return [200, 200, 200, 160];
  const t = Math.max(0, Math.min(1, value / max));
  const light = [255, 255, 220];
  const dark = [0, 104, 55];
  return lerpColor(light, dark, t);
}

/** Sequential: light → dark for demographics. value in [0, max]. */
function sequentialPurple(value, max = 100) {
  if (value == null) return [200, 200, 200, 160];
  const t = Math.max(0, Math.min(1, value / max));
  const light = [240, 230, 250];
  const dark = [80, 20, 140];
  return lerpColor(light, dark, t);
}

/**
 * Layer configuration registry.
 * Each entry defines how to color features and what to show in the legend.
 */
export const LAYER_CONFIGS = {
  swing: {
    label: "Presidential Swing",
    getColor: (props) => divergingBlueRed(props.swing, 20),
    legendType: "diverging",
    legendLabels: ["D +20", "Even", "R +20"],
    legendColors: [[30, 80, 220], [255, 255, 255], [220, 50, 30]],
    tooltipFields: [
      { key: "swing", label: "Swing", fmt: (v) => `${v > 0 ? "R" : "D"} +${Math.abs(v).toFixed(1)}` },
      { key: "rep_pct_y2", label: "R% (latest)", fmt: (v) => `${v}%` },
      { key: "rep_pct_y1", label: "R% (prior)", fmt: (v) => `${v}%` },
      { key: "total_votes", label: "Total Votes", fmt: (v) => v?.toLocaleString() },
    ],
  },
  registration: {
    label: "Party Registration",
    colorSchemes: {
      purple: {
        label: "Blue-Purple-Red",
        getColor: (props) => divergingParty(props.rep_pct, props.dem_pct),
        legendColors: [[30, 80, 220], [160, 100, 180], [220, 50, 30]],
      },
      bwr: {
        label: "Blue-White-Red",
        getColor: (props) => divergingPartyBWR(props.rep_pct, props.dem_pct),
        legendColors: [[30, 80, 220], [255, 255, 255], [220, 50, 30]],
      },
    },
    defaultColorScheme: "purple",
    getColor: (props) => divergingParty(props.rep_pct, props.dem_pct),
    legendType: "diverging",
    legendLabels: ["D +60", "Even", "R +60"],
    legendColors: [[30, 80, 220], [160, 100, 180], [220, 50, 30]],
    tooltipFields: [
      { key: "dem_pct", label: "Dem %", fmt: (v) => `${v}%` },
      { key: "rep_pct", label: "Rep %", fmt: (v) => `${v}%` },
      { key: "una_pct", label: "Unaff %", fmt: (v) => `${v}%` },
      { key: "total", label: "Total Reg.", fmt: (v) => v?.toLocaleString() },
    ],
  },
  turnout: {
    label: "Voter Turnout",
    colorSchemes: {
      full: {
        label: "Full Range (0–100%)",
        getColor: (props) => sequentialGreen(props.overall_turnout, 100),
        legendColors: [[255, 255, 220], [128, 180, 138], [0, 104, 55]],
        legendLabels: ["0%", "50%", "100%"],
      },
      stretched: {
        label: "Stretched (65–95%)",
        getColor: (props) => {
          const v = props.overall_turnout;
          if (v == null) return [200, 200, 200, 160];
          const t = Math.max(0, Math.min(1, (v - 65) / 30));
          return lerpColor([255, 255, 220], [0, 104, 55], t);
        },
        legendColors: [[255, 255, 220], [128, 180, 138], [0, 104, 55]],
        legendLabels: ["65%", "80%", "95%"],
      },
    },
    defaultColorScheme: "stretched",
    getColor: (props) => sequentialGreen(props.overall_turnout, 100),
    legendType: "sequential",
    legendLabels: ["65%", "80%", "95%"],
    legendColors: [[255, 255, 220], [128, 180, 138], [0, 104, 55]],
    tooltipFields: [
      { key: "overall_turnout", label: "Overall", fmt: (v) => `${v}%` },
      { key: "rep_turnout", label: "Rep Turnout", fmt: (v) => `${v}%` },
      { key: "dem_turnout", label: "Dem Turnout", fmt: (v) => `${v}%` },
      { key: "una_turnout", label: "Unaff Turnout", fmt: (v) => `${v}%` },
      { key: "total_registered", label: "Registered", fmt: (v) => v?.toLocaleString() },
    ],
  },
  "vap-turnout": {
    label: "Eligible Pop. Turnout",
    getColor: (props) => sequentialGreen(props.vap_turnout, 100),
    legendType: "sequential",
    legendLabels: ["0%", "50%", "100%"],
    legendColors: [[255, 255, 220], [128, 180, 138], [0, 104, 55]],
    tooltipFields: [
      { key: "vap_turnout", label: "VAP Turnout", fmt: (v) => `${v}%` },
      { key: "total_votes", label: "Votes Cast", fmt: (v) => v?.toLocaleString() },
      { key: "pop_18_plus", label: "Pop 18+", fmt: (v) => v?.toLocaleString() },
    ],
  },
  demographics: {
    label: "Demographics",
    getColor: (props) => sequentialPurple(props.pct_bachelors, 70),
    legendType: "sequential",
    legendLabels: ["0%", "35%", "70%"],
    legendColors: [[240, 230, 250], [160, 125, 195], [80, 20, 140]],
    tooltipFields: [
      { key: "pct_white", label: "White %", fmt: (v) => `${v}%` },
      { key: "pct_black", label: "Black %", fmt: (v) => `${v}%` },
      { key: "pct_hispanic", label: "Hispanic %", fmt: (v) => `${v}%` },
      { key: "median_income", label: "Med. Income", fmt: (v) => `$${v?.toLocaleString()}` },
      { key: "pct_bachelors", label: "Bachelor's+", fmt: (v) => `${v}%` },
      { key: "pct_poverty", label: "Poverty %", fmt: (v) => `${v}%` },
    ],
  },
};
