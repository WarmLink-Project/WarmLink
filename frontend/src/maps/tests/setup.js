import "@testing-library/jest-dom/vitest";

// jsdom lacks SVG support; Leaflet probes createSVGRect at import time to pick a vector renderer.
if (!SVGElement.prototype.createSVGRect) SVGElement.prototype.createSVGRect = () => ({});

window.scrollTo = () => {}; // Leaflet's keyboard handler calls it on map focus

// jsdom has no object URLs; ProofUpload previews need them.
if (!URL.createObjectURL) URL.createObjectURL = () => "blob:test";
if (!URL.revokeObjectURL) URL.revokeObjectURL = () => {};
