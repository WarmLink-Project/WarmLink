import { describe, it, expect } from "vitest";
import { isValidCoord, splitMarkers, filterMarkers, distinctValues } from "../internal/markerUtils.js";
import { validateProofFile, PROOF_MAX_BYTES } from "../internal/proofFile.js";
import data from "../fixtures/map.markers.demo.json";

describe("isValidCoord", () => {
  it("accepts real coordinates", () => expect(isValidCoord(28.6, 77.2)).toBe(true));
  it.each([[null, 77], [28, undefined], [NaN, 1], ["28", "77"], [91, 0], [0, 181]])("rejects %s,%s", (a, b) =>
    expect(isValidCoord(a, b)).toBe(false));
});

describe("splitMarkers", () => {
  it("hides markers with missing coordinates and counts them", () => {
    const { valid, hidden } = splitMarkers([...data.markers, { marker_id: "X", kind: "REQUEST", lat: null, lng: null }, null]);
    expect(valid).toHaveLength(11);
    expect(hidden).toBe(2);
  });
  it("handles non-array input", () => expect(splitMarkers(undefined)).toEqual({ valid: [], hidden: 0 }));
});

describe("filterMarkers", () => {
  const m = data.markers;
  it("seed has 8 requests and 3 depots", () => {
    expect(filterMarkers(m, { kind: ["REQUEST"] })).toHaveLength(8);
    expect(filterMarkers(m, { kind: ["DEPOT"] })).toHaveLength(3);
  });
  it("combines filters with AND across fields, OR within a field", () => {
    expect(filterMarkers(m, { kind: ["REQUEST"], severity: ["HIGH", "CRITICAL"] })).toHaveLength(5);
    expect(filterMarkers(m, { kind: ["REQUEST"], status: ["REJECTED"] })).toHaveLength(1);
  });
  it("empty filters return everything", () => expect(filterMarkers(m, {})).toHaveLength(11));
  it("depots (null severity) are excluded by a severity filter", () =>
    expect(filterMarkers(m, { severity: ["LOW"] }).map((x) => x.marker_id)).toEqual(["REQ-0006"]));
});

describe("distinctValues", () => {
  it("skips nulls", () => expect(distinctValues(data.markers, "kind").sort()).toEqual(["DEPOT", "REQUEST"]));
});

describe("validateProofFile", () => {
  const f = (type, size) => ({ type, size });
  it("accepts jpeg under 5 MB", () => expect(validateProofFile(f("image/jpeg", 1000))).toBeNull());
  it("rejects wrong type", () => expect(validateProofFile(f("application/pdf", 1000))).toMatch(/JPEG/));
  it("rejects oversize", () => expect(validateProofFile(f("image/png", PROOF_MAX_BYTES + 1))).toMatch(/5 MB/));
  it("rejects empty and missing", () => {
    expect(validateProofFile(f("image/png", 0))).toMatch(/empty/);
    expect(validateProofFile(null)).toMatch(/Choose/);
  });
});
