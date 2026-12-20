import { useMemo } from "react";
import { Marker, Polyline, Popup } from "react-leaflet";
import BaseMap from "./internal/BaseMap.jsx";
import { makeMarkerIcon } from "./internal/markerIcons.js";
import { MARKER_KINDS, isValidCoord } from "./internal/markerUtils.js";

const humanize = (v) => String(v).replaceAll("_", " ").toLowerCase();

/**
 * One delivery: pickup depot -> drop point, joined by a straight line (not a routed path).
 * Takes the Delivery object from GET /deliveries/{id} because map markers carry no pickup coordinates.
 *
 * @param {object} delivery  Delivery entity (section 6.3)
 * @param {string} height    CSS height, default "320px"
 * @param {string} severity  optional request severity, colours the drop marker
 */
export default function DeliveryMap({ delivery, height = "320px", severity }) {
  const pickup = delivery?.pickup_location;
  const drop = delivery?.drop_location;
  const hasPickup = !!pickup && isValidCoord(pickup.lat, pickup.lng);
  const hasDrop = !!drop && isValidCoord(drop.lat, drop.lng);

  const points = useMemo(() => {
    const p = [];
    if (hasPickup) p.push([pickup.lat, pickup.lng]);
    if (hasDrop) p.push([drop.lat, drop.lng]);
    return p;
  }, [hasPickup, hasDrop, pickup, drop]);

  if (!delivery) {
    return <div role="status" className="rounded-lg border border-gray-200 p-4 text-sm text-gray-600">No delivery selected.</div>;
  }

  const pickupMarker = { kind: MARKER_KINDS.DEPOT, severity: null };
  const dropMarker = { kind: MARKER_KINDS.DELIVERY, severity: severity ?? null };

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span className="font-semibold">{delivery.delivery_id}</span>
        <span className="rounded-full bg-gray-100 px-2 py-0.5 text-xs capitalize" data-testid="delivery-status">{humanize(delivery.status)}</span>
        <span className="text-gray-500">{delivery.request_id}</span>
      </div>
      <BaseMap height={height} fitPoints={points} ariaLabel="Delivery route map">
        {hasPickup && (
          <Marker position={[pickup.lat, pickup.lng]} icon={makeMarkerIcon(pickupMarker)} title="Pickup depot">
            <Popup><div className="text-sm"><b>Pickup</b><br />{delivery.depot_id}</div></Popup>
          </Marker>
        )}
        {hasDrop && (
          <Marker position={[drop.lat, drop.lng]} icon={makeMarkerIcon(dropMarker)} title="Drop-off">
            <Popup><div className="text-sm"><b>Drop-off</b><br />{drop.address ?? delivery.request_id}</div></Popup>
          </Marker>
        )}
        {hasPickup && hasDrop && (
          <Polyline positions={points} pathOptions={{ color: "#374151", weight: 3, dashArray: "6 8" }} />
        )}
      </BaseMap>
      {(!hasPickup || !hasDrop) && (
        <p role="status" className="text-xs text-amber-700" data-testid="delivery-missing">
          {!hasPickup && !hasDrop ? "Pickup and drop-off coordinates are missing." : !hasPickup ? "Pickup coordinates are missing." : "Drop-off coordinates are missing."}
        </p>
      )}
    </div>
  );
}
