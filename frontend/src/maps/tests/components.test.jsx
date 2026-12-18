import { describe, it, expect, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { RequestsMap, DeliveryMap, ProofUpload } from "../index.js";
import seed from "../fixtures/map.markers.demo.json";
import withDeliveries from "../fixtures/map.markers.with-deliveries.demo.json";
import delivery from "../fixtures/delivery.demo.json";

const icons = (container) => container.querySelectorAll(".leaflet-marker-icon");

describe("RequestsMap", () => {
  it("renders 8 requests and 3 depots from the seed fixture", () => {
    const { container } = render(<RequestsMap markers={seed.markers} />);
    expect(icons(container)).toHaveLength(11);
    expect(container.querySelectorAll(".warmlink-marker-request")).toHaveLength(8);
    expect(container.querySelectorAll(".warmlink-marker-depot")).toHaveLength(3);
    expect(screen.getByTestId("map-summary")).toHaveTextContent("Showing 11 of 11");
  });

  it("renders all three marker kinds", () => {
    const { container } = render(<RequestsMap markers={withDeliveries.markers} />);
    expect(container.querySelectorAll(".warmlink-marker-delivery")).toHaveLength(7);
    expect(container.querySelectorAll(".warmlink-marker-request")).toHaveLength(8);
  });

  it("filters by kind via the chips", async () => {
    const { container } = render(<RequestsMap markers={seed.markers} />);
    await userEvent.click(screen.getByRole("button", { name: "Depots" }));
    expect(icons(container)).toHaveLength(3);
    await userEvent.click(screen.getByRole("button", { name: "Clear filters" }));
    expect(icons(container)).toHaveLength(11);
  });

  it("applies initial filters and shows a no-match message", () => {
    const { container } = render(<RequestsMap markers={seed.markers} filters={{ kind: ["REQUEST"], severity: ["LOW"], status: ["APPROVED"] }} />);
    expect(icons(container)).toHaveLength(0);
    expect(screen.getByText(/No markers match/)).toBeInTheDocument();
  });

  it("hides markers without coordinates and says so", () => {
    const bad = [...seed.markers, { marker_id: "REQ-9999", kind: "REQUEST", lat: null, lng: null, label: "x", severity: "LOW", status: "APPROVED", ref_id: "REQ-9999" }];
    const { container } = render(<RequestsMap markers={bad} />);
    expect(icons(container)).toHaveLength(11);
    expect(screen.getByTestId("hidden-note")).toHaveTextContent("1 hidden");
  });

  it("shows an empty state for no markers", () => {
    const { container } = render(<RequestsMap markers={[]} />);
    expect(icons(container)).toHaveLength(0);
    expect(screen.getByText("No locations to show yet.")).toBeInTheDocument();
    expect(screen.queryByTestId("map-filters")).toBeNull();
  });

  it("shows loading and error states", () => {
    const { rerender } = render(<RequestsMap markers={[]} loading />);
    expect(screen.getByText(/Loading map data/)).toBeInTheDocument();
    rerender(<RequestsMap markers={[]} error="Could not load map data." />);
    expect(screen.getByRole("alert")).toHaveTextContent("Could not load map data.");
  });

  it("calls onSelect and shows a popup without personal data", async () => {
    const onSelect = vi.fn();
    const { container } = render(<RequestsMap markers={seed.markers} onSelect={onSelect} />);
    await userEvent.click(container.querySelector(".warmlink-marker-request"));
    expect(onSelect).toHaveBeenCalledOnce();
    expect(onSelect.mock.calls[0][0].kind).toBe("REQUEST");
    const popup = await screen.findByTestId("marker-popup");
    expect(within(popup).getByText("ID")).toBeInTheDocument();
    expect(popup.textContent).not.toMatch(/requester|USR-|description|address/i);
  });

  it("can hide filters", () => {
    render(<RequestsMap markers={seed.markers} showFilters={false} />);
    expect(screen.queryByTestId("map-filters")).toBeNull();
  });
});

describe("DeliveryMap", () => {
  it("draws pickup and drop markers and the status", () => {
    const { container } = render(<DeliveryMap delivery={delivery} />);
    expect(icons(container)).toHaveLength(2);
    expect(screen.getByTestId("delivery-status")).toHaveTextContent("in transit");
    expect(screen.queryByTestId("delivery-missing")).toBeNull();
  });
  it("reports missing coordinates instead of inventing them", () => {
    const { container } = render(<DeliveryMap delivery={{ ...delivery, drop_location: { lat: null, lng: null } }} />);
    expect(icons(container)).toHaveLength(1);
    expect(screen.getByTestId("delivery-missing")).toHaveTextContent("Drop-off coordinates are missing");
  });
  it("handles no delivery", () => {
    render(<DeliveryMap delivery={null} />);
    expect(screen.getByText("No delivery selected.")).toBeInTheDocument();
  });
});

describe("ProofUpload", () => {
  const file = (name, type, size = 100) => {
    const f = new File(["x"], name, { type });
    Object.defineProperty(f, "size", { value: size });
    return f;
  };

  it("rejects a PDF and keeps submit disabled", async () => {
    render(<ProofUpload onSubmit={vi.fn()} />);
    await userEvent.upload(screen.getByTestId("proof-input"), file("a.pdf", "application/pdf"), { applyAccept: false });
    expect(screen.getByTestId("proof-error")).toHaveTextContent(/JPEG/);
    expect(screen.getByRole("button", { name: /Upload proof/ })).toBeDisabled();
  });

  it("submits a valid image and shows success", async () => {
    const onSubmit = vi.fn().mockResolvedValue();
    render(<ProofUpload onSubmit={onSubmit} />);
    await userEvent.upload(screen.getByTestId("proof-input"), file("a.jpg", "image/jpeg"));
    await userEvent.click(screen.getByRole("button", { name: /Upload proof/ }));
    expect(onSubmit).toHaveBeenCalledOnce();
    expect(await screen.findByText("Proof uploaded.")).toBeInTheDocument();
  });

  it("shows the error thrown by onSubmit and allows retry", async () => {
    const onSubmit = vi.fn().mockRejectedValue(new Error("Upload failed: network"));
    render(<ProofUpload onSubmit={onSubmit} />);
    await userEvent.upload(screen.getByTestId("proof-input"), file("a.png", "image/png"));
    await userEvent.click(screen.getByRole("button", { name: /Upload proof/ }));
    expect(await screen.findByTestId("proof-error")).toHaveTextContent("Upload failed: network");
    expect(screen.getByRole("button", { name: /Upload proof/ })).toBeEnabled();
  });
});
