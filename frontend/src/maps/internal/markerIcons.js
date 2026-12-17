import L from "leaflet";
import { MARKER_KINDS, markerColor } from "./markerUtils.js";

// Shapes by kind: circle = REQUEST, square = DEPOT, pin = DELIVERY. Colour = severity.
// divIcon (not Leaflet's PNG icons) so nothing breaks under Vite asset hashing.
function shapeHtml(kind, color, selected) {
  const ring = selected ? "box-shadow:0 0 0 3px #111827;" : "box-shadow:0 1px 3px rgba(0,0,0,.5);";
  const base = `background:${color};border:2px solid #fff;${ring}`;
  if (kind === MARKER_KINDS.DEPOT) {
    return `<div style="${base}width:20px;height:20px;border-radius:3px;"></div>`;
  }
  if (kind === MARKER_KINDS.DELIVERY) {
    // teardrop pin: rotated square with three rounded corners
    return `<div style="${base}width:22px;height:22px;border-radius:50% 50% 50% 0;transform:rotate(-45deg);"></div>`;
  }
  return `<div style="${base}width:18px;height:18px;border-radius:50%;"></div>`;
}

export function makeMarkerIcon(marker, selected = false) {
  const color = markerColor(marker);
  return L.divIcon({
    className: `warmlink-marker warmlink-marker-${String(marker.kind).toLowerCase()}`,
    html: shapeHtml(marker.kind, color, selected),
    iconSize: [24, 24],
    iconAnchor: [12, 12],
    popupAnchor: [0, -12],
  });
}
