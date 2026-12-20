# maps (Maps-Ops)

Leaflet + OpenStreetMap components for WarmLink. Props only: nothing in here calls an API.
Frontend fetches data through `services/` and passes it in. Frontend does not edit these files.

```jsx
import { RequestsMap, DeliveryMap, ProofUpload } from "../maps";
```

## Components

### `<RequestsMap />`
Shows `GET /map/markers` data. Colour = severity, shape = kind (circle request, square depot, pin delivery).

| Prop | Type | Default | Notes |
|---|---|---|---|
| `markers` | `Marker[]` | `[]` | `data.markers` from the API |
| `height` | string | `"480px"` | any CSS height; width is fluid |
| `showFilters` | boolean | `true` | kind / severity / status chips, built from the data present |
| `filters` | `{kind?,severity?,status?}` of arrays | none | initial filter state |
| `loading` | boolean | `false` | overlay spinner |
| `error` | string or null | `null` | replaces the map with an alert |
| `onSelect` | `(marker) => void` | none | fired on marker click; use it to open Frontend's detail panel |

Markers whose `lat`/`lng` are missing or out of range are not drawn and are counted under the map
("N hidden (no coordinates)"). Coordinates are never guessed or geocoded.
Popups show only ID, label, type, severity and status.

### `<DeliveryMap />`
`delivery` (Delivery from `GET /deliveries/{id}`), optional `height` (`"320px"`), optional `severity` to colour the drop pin.
Draws pickup depot to drop point as a straight dashed line (not a routed path).

### `<ProofUpload />`
`onSubmit(file) => Promise<void>` (required), `disabled`, `submitLabel`.
Validates type (JPEG/PNG/WebP) and size (<= 5 MB), previews the photo, shows upload progress and errors.
Frontend's `onSubmit` does: presign (`DELIVERY_PROOF`) -> S3 POST -> `PATCH /deliveries/{id}/status` with `proof_key`.

## Setup in the main app
`leaflet`, `react-leaflet@^4` (React 18), `lucide-react`. Leaflet's CSS is imported inside `internal/BaseMap.jsx`.
Tailwind must scan this folder (`content` globs, or `@source "./maps"` in Tailwind 4).
Uses `../constants/enums.js` (generated) for `SEVERITY`.

## Sample marker JSON
```json
{ "markers": [
  { "marker_id": "REQ-0002", "kind": "REQUEST", "lat": 28.67, "lng": 77.25, "label": "40 people, CRITICAL", "severity": "CRITICAL", "status": "APPROVED", "ref_id": "REQ-0002" },
  { "marker_id": "DEP-0001", "kind": "DEPOT", "lat": 28.6315, "lng": 77.2167, "label": "Connaught Place depot", "severity": null, "status": null, "ref_id": "DEP-0001" },
  { "marker_id": "DEL-0002", "kind": "DELIVERY", "lat": 28.67, "lng": 77.25, "label": "Delivery to Yamuna Pushta", "severity": "CRITICAL", "status": "IN_TRANSIT", "ref_id": "DEL-0002" } ] }
```
`fixtures/*.demo.json` are DEMO DATA generated from the seed builder (`python scripts/seed_demo_data.py --export-fixtures frontend/src/maps/fixtures`), so IDs and coordinates match the seeded database. Do not edit them by hand.

## Run the standalone demo
```bash
cd frontend/src/maps && npm install && npm run dev   # opens /demo/index.html
```
The demo page has dataset switches (seed, seed + deliveries, bad coordinates, empty) plus loading and error toggles.

## Test
```bash
cd frontend/src/maps && npm test
```
