import { KIND_LABELS } from "./markerUtils.js";

const humanize = (v) => String(v).replaceAll("_", " ").toLowerCase();

/**
 * Popup body. Shows only fields present on the marker (section 7.10):
 * ID, label, kind, severity, status. No personal data is ever added here.
 * Resource requirements are shown by Frontend's side panel after onSelect (decision 2).
 */
export default function MarkerPopup({ marker }) {
  return (
    <div className="text-sm leading-snug min-w-[160px]" data-testid="marker-popup">
      <div className="font-semibold">{marker.label}</div>
      <dl className="mt-1 grid grid-cols-[auto_1fr] gap-x-2 gap-y-0.5">
        <dt className="text-gray-500">ID</dt>
        <dd>{marker.ref_id ?? marker.marker_id}</dd>
        <dt className="text-gray-500">Type</dt>
        <dd>{KIND_LABELS[marker.kind] ?? marker.kind}</dd>
        {marker.severity && (<><dt className="text-gray-500">Severity</dt><dd>{humanize(marker.severity)}</dd></>)}
        {marker.status && (<><dt className="text-gray-500">Status</dt><dd>{humanize(marker.status)}</dd></>)}
      </dl>
    </div>
  );
}
