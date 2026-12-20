import { useMemo, useState } from "react";
import { Marker, Popup } from "react-leaflet";
import { Loader2, MapPinOff, AlertTriangle } from "lucide-react";
import BaseMap from "./internal/BaseMap.jsx";
import MapFilters from "./internal/MapFilters.jsx";
import MarkerPopup from "./internal/MarkerPopup.jsx";
import useMarkerFilters from "./internal/useMarkerFilters.js";
import { makeMarkerIcon } from "./internal/markerIcons.js";
import { splitMarkers } from "./internal/markerUtils.js";

/**
 * Map of GET /map/markers data (requests, depots, deliveries).
 * Props only, no API calls: Frontend fetches via services and passes `markers`.
 *
 * @param {object[]} markers   data.markers from GET /map/markers
 * @param {string}   height    CSS height, default "480px"
 * @param {boolean}  showFilters  show kind/severity/status chips, default true
 * @param {{kind?:string[],severity?:string[],status?:string[]}} filters  initial filters
 * @param {boolean}  loading
 * @param {string|null} error   message to show instead of the map
 * @param {(marker:object)=>void} onSelect  called when a marker is clicked
 */
export default function RequestsMap({
  markers = [], height = "480px", showFilters = true, filters: initialFilters,
  loading = false, error = null, onSelect,
}) {
  const { valid, hidden } = useMemo(() => splitMarkers(markers), [markers]);
  const { filters, toggle, clear, filtered, active } = useMarkerFilters(valid, initialFilters);
  const [selectedId, setSelectedId] = useState(null);
  const fitPoints = useMemo(() => filtered.map((m) => [m.lat, m.lng]), [filtered]);

  if (error) {
    return (
      <div role="alert" style={{ minHeight: height }} className="flex items-center justify-center gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
        <AlertTriangle size={18} /> {error}
      </div>
    );
  }

  const empty = !loading && filtered.length === 0;

  return (
    <div className="flex flex-col gap-3">
      {showFilters && valid.length > 0 && (
        <MapFilters markers={valid} filters={filters} toggle={toggle} clear={clear} active={active} />
      )}
      <div className="relative">
        <BaseMap height={height} fitPoints={fitPoints} ariaLabel="Relief requests and depots map">
          {filtered.map((m) => (
            <Marker
              key={m.marker_id}
              position={[m.lat, m.lng]}
              icon={makeMarkerIcon(m, m.marker_id === selectedId)}
              title={m.label}
              eventHandlers={{
                click: () => { setSelectedId(m.marker_id); onSelect?.(m); },
              }}
            >
              <Popup><MarkerPopup marker={m} /></Popup>
            </Marker>
          ))}
        </BaseMap>
        {loading && (
          <div className="absolute inset-0 z-[1000] flex items-center justify-center gap-2 bg-white/70 text-sm text-gray-700" role="status">
            <Loader2 className="animate-spin" size={18} /> Loading map data…
          </div>
        )}
        {empty && (
          <div className="pointer-events-none absolute inset-x-0 top-4 z-[1000] mx-auto flex w-fit items-center gap-2 rounded-md bg-white px-3 py-2 text-sm text-gray-700 shadow" role="status">
            <MapPinOff size={16} />
            {active > 0 ? "No markers match the current filters." : "No locations to show yet."}
          </div>
        )}
      </div>
      <p className="text-xs text-gray-500" data-testid="map-summary">
        Showing {filtered.length} of {valid.length} locations
        {hidden > 0 && <> · <span data-testid="hidden-note">{hidden} hidden (no coordinates)</span></>}
      </p>
    </div>
  );
}
