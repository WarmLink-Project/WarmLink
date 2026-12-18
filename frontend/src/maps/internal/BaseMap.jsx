import { useEffect } from "react";
import { MapContainer, TileLayer, useMap } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { DEFAULT_CENTER, DEFAULT_ZOOM } from "./markerUtils.js";

/** Re-fits the viewport to the given [lat,lng] points whenever they change. */
function FitBounds({ points }) {
  const map = useMap();
  const key = points.map((p) => p.join(",")).join("|");
  useEffect(() => {
    if (points.length === 0) {
      map.setView(DEFAULT_CENTER, DEFAULT_ZOOM);
    } else if (points.length === 1) {
      map.setView(points[0], 14);
    } else {
      map.fitBounds(points, { padding: [40, 40], maxZoom: 15 });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, map]);
  return null;
}

/**
 * The single Leaflet implementation for WarmLink. Everything in maps/ is built on this.
 * Tiles: OpenStreetMap (attribution required by their tile policy).
 */
export default function BaseMap({ height = "480px", fitPoints = [], children, ariaLabel = "Relief map" }) {
  return (
    <div style={{ height }} className="relative w-full overflow-hidden rounded-lg border border-gray-200" role="region" aria-label={ariaLabel}>
      <MapContainer center={DEFAULT_CENTER} zoom={DEFAULT_ZOOM} scrollWheelZoom className="h-full w-full z-0">
        <TileLayer
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          maxZoom={19}
        />
        <FitBounds points={fitPoints} />
        {children}
      </MapContainer>
    </div>
  );
}
