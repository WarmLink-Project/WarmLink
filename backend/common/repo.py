"""Data access for all owners. Returns plain dicts with int/float numbers.

Only Backend edits this file. Ask for new functions with the exact signature you need.
"""
from common import audit
from common.enums import AuditAction, DeliveryStatus, RequestStatus
from common.errors import InvalidTransition, NotFound, StaleVersion
from common.store import Increment, Put, TransactionFailed, store
from common.timeutil import now


def _newest(items: list, id_field: str) -> list:
    return sorted(items, key=lambda i: (i["created_at"], i[id_field]), reverse=True)


# Requests
def get_request(request_id: str) -> dict | None:
    return store().get("requests", request_id)


def list_requests(requester_id: str | None = None) -> list[dict]:
    items = store().scan("requests")
    return _newest([i for i in items if requester_id is None or i["requester_id"] == requester_id], "request_id")


def list_requests_by_status(statuses: list[str]) -> list[dict]:
    return _newest([i for status in dict.fromkeys(statuses)
                    for i in store().query_status("requests", str(status))], "request_id")


def new_request_put(request: dict) -> Put:
    return Put("requests", request, new=True)


def update_request_tx(request: dict, expected_version: int, expected_status: str, extra: list[Put]) -> None:
    """Raises TransactionFailed if the request changed since it was read."""
    put = Put("requests", request, expect={"version": expected_version, "status": str(expected_status)})
    store().transact([put, *extra])


# Inventory (changed only by donations and allocation commit)
def list_inventory() -> list[dict]:
    return sorted(store().scan("inventory"), key=lambda i: i["inventory_id"])


def get_inventory(inventory_id: str) -> dict | None:
    return store().get("inventory", inventory_id)


def credit_inventory(inventory_id: str, quantity: int) -> Increment:
    return Increment("inventory", inventory_id, add={"quantity_available": quantity, "version": 1},
                     set={"updated_at": now()})


def reserve_inventory(inventory_id: str, quantity: int) -> Increment:
    """Fails the transaction if stock is short, so it can never go negative."""
    return Increment("inventory", inventory_id, add={"quantity_available": -quantity, "version": 1},
                     set={"updated_at": now()}, at_least={"quantity_available": quantity})


# Donations and audit
def list_donations(donor_id: str | None = None) -> list[dict]:
    items = store().scan("donations")
    return _newest([i for i in items if donor_id is None or i["donor_id"] == donor_id], "donation_id")


def list_audit() -> list[dict]:
    return _newest(store().scan("audit"), "audit_id")


# Allocations and deliveries
def get_allocation(allocation_id: str) -> dict | None:
    return store().get("allocations", allocation_id)


def list_allocations() -> list[dict]:
    return _newest(store().scan("allocations"), "allocation_id")


def get_delivery(delivery_id: str) -> dict | None:
    return store().get("deliveries", delivery_id)


def list_deliveries(volunteer_id: str | None = None) -> list[dict]:
    items = store().scan("deliveries")
    return _newest([i for i in items if volunteer_id is None or i["volunteer_id"] == volunteer_id], "delivery_id")


def new_delivery_put(delivery: dict) -> Put:
    """Use as one of the puts returned to common.idempotency.create."""
    return Put("deliveries", delivery, new=True)


def update_delivery(delivery: dict, expected_status: str, extra: list[Put] = ()) -> None:
    """For non-final status steps. Raises TransactionFailed if the status moved on."""
    store().transact([Put("deliveries", delivery, expect={"status": str(expected_status)}), *extra])


def delivery_lock_put(delivery: dict) -> Put:
    """Add to the create transaction: blocks a second delivery for the same
    allocation, request and depot (ALREADY_EXISTS)."""
    key = "delivery#" + "#".join(delivery[k] for k in ("allocation_id", "request_id", "depot_id"))
    return Put("idempotency", {"idem_key": key, "delivery_id": delivery["delivery_id"]}, new=True)


def commit_allocation_tx(allocation: dict, request_updates: list[dict],
                         inventory_decrements: dict[str, int], extra: list[Put]) -> list:
    """Operations for one all-or-nothing commit. Inventory operations come first.

    request_updates are full requests carrying the NEW state, with version still
    set to the value that was read.
    """
    operations = [reserve_inventory(i, q) for i, q in inventory_decrements.items()]
    operations += [
        Put("requests", {**r, "version": r["version"] + 1},
            expect={"version": r["version"]})
        for r in request_updates
    ]
    return [*operations, Put("allocations", allocation, new=True), *extra]


def record_delivery_tx(delivery_id: str, actor: dict, proof_key: str, notes: str = "") -> dict:
    """IN_TRANSIT -> DELIVERED: updates delivery, request quantities and status.

    The caller checks ownership and the proof_key prefix. Returns the delivery.
    """
    for _ in range(5):
        delivery = get_delivery(delivery_id)
        if delivery is None:
            raise NotFound("Delivery not found")
        if delivery["status"] != DeliveryStatus.IN_TRANSIT:
            raise InvalidTransition("Only a delivery in transit can be marked delivered")
        request = get_request(delivery["request_id"])
        if request is None:
            raise NotFound("Request not found")

        stamp = now()
        delivered = {i["resource_type"]: i["quantity"] for i in delivery["items"]}
        items = [{**i, "quantity_delivered": i["quantity_delivered"] + delivered.get(i["resource_type"], 0)}
                 for i in request["items"]]
        complete = all(i["quantity_delivered"] >= i["quantity_requested"] for i in items)
        updated_request = {
            **request, "items": items, "version": request["version"] + 1, "updated_at": stamp,
            "status": RequestStatus.FULFILLED.value if complete else request["status"],
        }
        updated = {
            **delivery, "status": DeliveryStatus.DELIVERED.value, "notes": notes or delivery.get("notes", ""),
            "proof": {"s3_key": proof_key, "uploaded_at": stamp}, "updated_at": stamp,
            "status_history": [*delivery["status_history"],
                               {"status": DeliveryStatus.DELIVERED.value, "at": stamp, "by": actor["user_id"]}],
        }
        log = audit.entry(actor, AuditAction.DELIVERY_STATUS_CHANGED, "DELIVERY", delivery_id,
                          {"status": DeliveryStatus.DELIVERED.value})
        try:
            store().transact([
                Put("deliveries", updated, expect={"status": DeliveryStatus.IN_TRANSIT.value}),
                Put("requests", updated_request, expect={"version": request["version"]}),
                log,
            ])
            return updated
        except TransactionFailed:
            continue  # re-read: either the request or the delivery moved on
    raise StaleVersion()
