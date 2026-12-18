import { useCallback, useMemo, useState } from "react";
import { filterMarkers } from "./markerUtils.js";

/** Holds { kind, severity, status } filter arrays and returns the filtered markers. */
export default function useMarkerFilters(markers, initial = {}) {
  const [filters, setFilters] = useState({
    kind: initial.kind ?? [],
    severity: initial.severity ?? [],
    status: initial.status ?? [],
  });

  const toggle = useCallback((field, value) => {
    setFilters((prev) => {
      const has = prev[field].includes(value);
      return { ...prev, [field]: has ? prev[field].filter((v) => v !== value) : [...prev[field], value] };
    });
  }, []);

  const clear = useCallback(() => setFilters({ kind: [], severity: [], status: [] }), []);
  const filtered = useMemo(() => filterMarkers(markers, filters), [markers, filters]);
  const active = filters.kind.length + filters.severity.length + filters.status.length;

  return { filters, toggle, clear, filtered, active };
}
