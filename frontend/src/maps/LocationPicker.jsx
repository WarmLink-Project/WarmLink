import { useEffect } from "react";
import { Marker, useMap, useMapEvents } from "react-leaflet";
import { LocateFixed } from "lucide-react";
import { useState } from "react";
import BaseMap from "./internal/BaseMap.jsx";
import { makeMarkerIcon } from "./internal/markerIcons.js";
import { isValidCoord } from "./internal/markerUtils.js";

// 6 decimals is about 0.1 m, more than enough, and keeps the JSON tidy.
const round6 = (n) => Math.round(n * 1e6) / 1e6;
const PICK_ICON = makeMarkerIcon({ kind: "REQUEST", severity: null }, true);

function ClickToPick({ onPick, disabled }) {
  useMapEvents({
    click(e) {
      if (!disabled) onPick(e.latlng.lat, e.latlng.lng);
    },
  });
  return null;
}

/** Moves the viewport only when `target` changes (e.g. "use my location"), never on every click. */
function FlyTo({ target }) {
  const map = useMap();
  useEffect(() => {
    if (target) map.flyTo(target, Math.max(map.getZoom(), 15));
  }, [target, map]);
  return null;
}

/**
 * Lets a requester drop (or drag) one pin and returns plain coordinates.
 *
 * Props
 *  value     {lat, lng} | null   controlled value; null = nothing chosen yet
 *  onChange  ({lat, lng}) => void
 *  height    CSS height, default "320px"
 *  disabled  boolean
 *
 * Returns coordinates only, in the same shape as the API's `location` object (architecture D13).
 * It never geocodes; the address text stays whatever the requester types.
 */
export default function LocationPicker({ value = null, onChange, height = "320px", disabled = false }) {
  const [flyTarget, setFlyTarget] = useState(null);
  const [geoError, setGeoError] = useState("");
  const has = value && isValidCoord(value.lat, value.lng);

  function pick(lat, lng) {
    onChange?.({ lat: round6(lat), lng: round6(lng) });
  }

  function useMyLocation() {
    setGeoError("");
    if (!navigator.geolocation) {
      setGeoError("Your browser does not support location access. Tap the map instead.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        pick(pos.coords.latitude, pos.coords.longitude);
        setFlyTarget([pos.coords.latitude, pos.coords.longitude]);
      },
      () => setGeoError("Could not get your location. Tap the map instead."),
      { enableHighAccuracy: true, timeout: 10000 },
    );
  }

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
        <span className="text-wl-text-muted">
          {has
            ? `Selected: ${value.lat.toFixed(5)}, ${value.lng.toFixed(5)} (drag the pin to adjust)`
            : "Tap the map to mark where help is needed."}
        </span>
        <button
          type="button"
          onClick={useMyLocation}
          disabled={disabled}
          className="inline-flex items-center gap-1.5 rounded-lg border border-wl-border bg-white px-3 py-1.5 text-xs font-medium text-wl-navy transition-colors hover:border-wl-orange hover:bg-wl-orange-soft/60 disabled:opacity-50"
        >
          <LocateFixed className="h-4 w-4" aria-hidden="true" />
          Use my location
        </button>
      </div>

      <BaseMap height={height} ariaLabel="Pick request location">
        <ClickToPick onPick={pick} disabled={disabled} />
        <FlyTo target={flyTarget} />
        {has && (
          <Marker
            position={[value.lat, value.lng]}
            icon={PICK_ICON}
            draggable={!disabled}
            eventHandlers={{
              dragend(e) {
                const p = e.target.getLatLng();
                pick(p.lat, p.lng);
              },
            }}
          />
        )}
      </BaseMap>

      {geoError && <p role="alert" className="text-xs text-red-700">{geoError}</p>}
    </div>
  );
}
