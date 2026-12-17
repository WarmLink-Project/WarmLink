import { useState } from "react";
import { RequestsMap, DeliveryMap, ProofUpload } from "../index.js";
import baseData from "../fixtures/map.markers.demo.json";
import withDeliveries from "../fixtures/map.markers.with-deliveries.demo.json";
import delivery from "../fixtures/delivery.demo.json";

const DATASETS = {
  "Seed (8 requests, 3 depots)": baseData.markers,
  "Seed + deliveries": withDeliveries.markers,
  "Includes a marker with no coordinates": [...baseData.markers, { marker_id: "REQ-9999", kind: "REQUEST", lat: null, lng: null, label: "bad", severity: "LOW", status: "APPROVED", ref_id: "REQ-9999" }],
  "Empty": [],
};

/** Standalone page, no API calls. Everything shown here is DEMO DATA. */
export default function MapDemoPage() {
  const [name, setName] = useState(Object.keys(DATASETS)[0]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [selected, setSelected] = useState(null);

  return (
    <main className="mx-auto max-w-5xl space-y-6 p-4">
      <header>
        <h1 className="text-xl font-semibold">WarmLink maps demo</h1>
        <p className="rounded bg-amber-100 px-2 py-1 text-sm text-amber-900">
          DEMO DATA with fixed demonstration coordinates. Not operational records.
        </p>
      </header>

      <section className="space-y-3">
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <label>Dataset{" "}
            <select value={name} onChange={(e) => setName(e.target.value)} className="rounded border px-2 py-1">
              {Object.keys(DATASETS).map((k) => <option key={k}>{k}</option>)}
            </select>
          </label>
          <label><input type="checkbox" checked={loading} onChange={(e) => setLoading(e.target.checked)} /> loading</label>
          <label><input type="checkbox" checked={!!error} onChange={(e) => setError(e.target.checked ? "Could not load map data." : null)} /> error</label>
        </div>
        <RequestsMap markers={DATASETS[name]} loading={loading} error={error} onSelect={setSelected} />
        <p className="text-sm text-gray-600">Selected: {selected ? `${selected.ref_id} (${selected.kind})` : "none"}</p>
      </section>

      <section className="space-y-3">
        <h2 className="font-medium">DeliveryMap</h2>
        <DeliveryMap delivery={delivery} severity="CRITICAL" />
      </section>

      <section className="space-y-3">
        <h2 className="font-medium">ProofUpload</h2>
        <ProofUpload onSubmit={() => new Promise((r) => setTimeout(r, 800))} />
      </section>
    </main>
  );
}
