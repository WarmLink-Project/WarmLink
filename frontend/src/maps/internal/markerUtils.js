import { SEVERITY } from "../../constants/enums.js";

// Marker kinds come from GET /map/markers (section 7.10); they are not in enums.json.
export const MARKER_KINDS = Object.freeze({
  REQUEST: "REQUEST",
  DEPOT: "DEPOT",
  DELIVERY: "DELIVERY",
});

export const KIND_LABELS = {
  REQUEST: "Requests",
  DEPOT: "Depots",
  DELIVERY: "Deliveries",
};

export const SEVERITY_COLORS = {
  [SEVERITY.LOW]: "#16a34a",
  [SEVERITY.MEDIUM]: "#ca8a04",
  [SEVERITY.HIGH]: "#ea580c",
  [SEVERITY.CRITICAL]: "#dc2626",
};
export const NEUTRAL_COLOR = "#2563eb"; // depots and markers without severity

export const DEFAULT_CENTER = [28.6139, 77.209]; // Delhi, only used when there is nothing to show
export const DEFAULT_ZOOM = 10;

/** True only for finite numbers inside valid lat/lng ranges. Never invents coordinates. */
export function isValidCoord(lat, lng) {
  return (
    typeof lat === "number" && typeof lng === "number" &&
    Number.isFinite(lat) && Number.isFinite(lng) &&
    lat >= -90 && lat <= 90 && lng >= -180 && lng <= 180
  );
}

/** Splits markers into drawable ones and ones hidden for missing/invalid coordinates. */
export function splitMarkers(markers) {
  const valid = [];
  let hidden = 0;
  for (const m of Array.isArray(markers) ? markers : []) {
    if (m && isValidCoord(m.lat, m.lng)) valid.push(m);
    else hidden += 1;
  }
  return { valid, hidden };
}

/** filters: { kind, severity, status }, each an array of allowed values; empty/undefined = no restriction. */
export function filterMarkers(markers, filters = {}) {
  const pass = (list, value) => !list || list.length === 0 || list.includes(value);
  return markers.filter(
    (m) => pass(filters.kind, m.kind) && pass(filters.severity, m.severity) && pass(filters.status, m.status),
  );
}

/** Distinct non-null values of a field, in first-seen order (for building filter chips). */
export function distinctValues(markers, field) {
  const seen = new Set();
  for (const m of markers) if (m[field] != null) seen.add(m[field]);
  return [...seen];
}

export function markerColor(marker) {
  return SEVERITY_COLORS[marker.severity] ?? NEUTRAL_COLOR;
}
