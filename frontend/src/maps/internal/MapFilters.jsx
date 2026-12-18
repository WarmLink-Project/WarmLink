import { KIND_LABELS, distinctValues } from "./markerUtils.js";

const humanize = (v) => String(v).replaceAll("_", " ").toLowerCase();

function Group({ title, field, values, selected, toggle, format }) {
  if (values.length === 0) return null;
  return (
    <fieldset className="flex flex-wrap items-center gap-1.5">
      <legend className="sr-only">{title}</legend>
      <span className="text-xs font-medium text-gray-500 mr-1" aria-hidden="true">{title}</span>
      {values.map((v) => {
        const on = selected.includes(v);
        return (
          <button
            key={v}
            type="button"
            aria-pressed={on}
            onClick={() => toggle(field, v)}
            className={`rounded-full border px-2.5 py-1 text-xs capitalize transition-colors ${
              on ? "bg-gray-900 text-white border-gray-900" : "bg-white text-gray-700 border-gray-300 hover:bg-gray-50"
            }`}
          >
            {format(v)}
          </button>
        );
      })}
    </fieldset>
  );
}

/** Chips built from the values actually present in the data, so filters never offer empty choices. */
export default function MapFilters({ markers, filters, toggle, clear, active }) {
  return (
    <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center sm:gap-x-4" data-testid="map-filters">
      <Group title="Type" field="kind" values={distinctValues(markers, "kind")} selected={filters.kind} toggle={toggle} format={(v) => KIND_LABELS[v] ?? v} />
      <Group title="Severity" field="severity" values={distinctValues(markers, "severity")} selected={filters.severity} toggle={toggle} format={humanize} />
      <Group title="Status" field="status" values={distinctValues(markers, "status")} selected={filters.status} toggle={toggle} format={humanize} />
      {active > 0 && (
        <button type="button" onClick={clear} className="text-xs text-blue-700 underline self-start">
          Clear filters
        </button>
      )}
    </div>
  );
}
