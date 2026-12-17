"""The ONLY place where operations/ touches Person 2's code.

Handlers receive a `Deps` bundle of plain callables. Tests pass in-memory fakes
(operations/tests/fakes.py); production uses `default_deps()`, which adapts P2's
`common/` modules. The exact signatures below are what P4 asks P2 for; see
operations/P2_INTERFACE_REQUESTS.md. If P2's real names differ, change `default_deps()` only.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional


class RepoConflict(Exception):
    """A conditional write failed because the stored status was no longer the expected one."""


class RepoDuplicate(Exception):
    """attribute_not_exists failed: a delivery for this (allocation, request, depot) already exists."""


class RepoStaleVersion(Exception):
    """The request's optimistic-lock `version` changed during record_delivery_tx."""


@dataclass
class Deps:
    # --- identity and responses (P2: common.auth, common.responses)
    get_caller: Callable[[dict], dict]
    """event -> {"user_id": str, "role": str}. Raises RuleError("UNAUTHENTICATED", ...) for bad/missing JWT."""
    ok: Callable[..., Any]
    """ok(data, status=200) -> Lambda proxy response with the section 7.1 success envelope."""
    error: Callable[..., Any]
    """error(code, message, details) -> Lambda proxy response with the section 7.1 error envelope."""

    # --- misc helpers
    now: Callable[[], str]
    """Current time as ISO-8601 UTC, e.g. 2026-12-18T11:00:00Z."""
    next_id: Callable[[str], str]
    """next_id("DEL") -> "DEL-0001" (atomic counter, D14)."""
    make_audit: Callable[..., dict]
    """make_audit(actor, action, entity_type, entity_id, details) -> AuditEvent dict (without persisting)."""
    presign_get: Callable[[str], Optional[str]]
    """S3 key -> 15-minute presigned GET URL, or None."""

    # --- reads
    get_allocation: Callable[[str], Optional[dict]]
    get_request: Callable[[str], Optional[dict]]
    get_depot: Callable[[str], Optional[dict]]
    """-> {"depot_id","name","lat","lng"} (common.depots)."""
    get_user: Callable[[str], Optional[dict]]
    """-> demo user {"user_id","name","role",...} (common.demo_users)."""
    get_delivery: Callable[[str], Optional[dict]]
    list_deliveries: Callable[..., list]
    """list_deliveries(status=None, volunteer_id=None, limit=50) -> [Delivery]."""
    find_delivery: Callable[[str, str, str], Optional[dict]]
    """find_delivery(allocation_id, request_id, depot_id) -> Delivery or None (scan is fine at demo scale)."""
    idempotency_get: Callable[[str, str], Optional[dict]]
    """idempotency_get(user_id, key) -> {"request_hash", "response": {"status", "data"}} or None."""

    # --- reads for analytics and the map (Scan is fine at demo scale, D12)
    list_requests: Callable[[], list]
    """All requests, any status."""
    list_inventory: Callable[[], list]
    """All inventory records (INV-0001..INV-0009)."""
    list_donations: Callable[[], list]
    list_depots: Callable[[], list]
    """-> [{"depot_id","name","lat","lng"}] (common.depots)."""

    # --- writes
    create_delivery: Callable[..., None]
    """create_delivery(delivery, audit, idem). One transaction: put delivery (attribute_not_exists),
    put audit, put idempotency record `idem` {"user_id","key","request_hash","response"}. Raises RepoDuplicate."""
    update_delivery_status: Callable[..., None]
    """update_delivery_status(delivery, expected_status, audit). Conditional on stored status == expected_status.
    Raises RepoConflict."""
    record_delivery_tx: Callable[..., None]
    """record_delivery_tx(delivery, expected_status, request_id, items, audit). One transaction: delivery -> DELIVERED
    (conditional on expected_status), request items quantity_delivered += items (versioned), request -> FULFILLED when every
    item is fully delivered, audit put. Raises RepoConflict or RepoStaleVersion."""


def default_deps() -> Deps:
    """Adapter over P2's common/ modules. Filled in at integration (build step 8), once P2 publishes signatures."""
    raise NotImplementedError(
        "operations.deps.default_deps() is wired to Person 2's common/ modules at integration. "
        "Until then pass `deps=` explicitly (tests use operations/tests/fakes.py)."
    )
