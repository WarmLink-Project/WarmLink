"""Connects operations/ (Maps-Ops) to common/ (Backend). Called from operations.deps.default_deps()."""
import time

from common import audit, auth, repo, storage
from common.depots import DEPOTS
from common.demo_users import DEMO_USERS
from common.errors import AppError
from common.ids import next_id
from common.responses import failure, success
from common.store import Put, TransactionFailed, store
from common.timeutil import now

_STATUS = {cls.code: cls.status for cls in AppError.__subclasses__()}
_STATUS.update({"VALIDATION_ERROR": 400, "INTERNAL_ERROR": 500})


def _depot(depot_id, depot):
    return {"depot_id": depot_id, "name": depot["depot_name"], **depot["location"]}


def build_deps(Deps, RepoConflict, RepoDuplicate, RepoStaleVersion):
    def get_caller(event):
        user = auth.authenticate(event)  # raises UNAUTHENTICATED
        event["user_id"] = user["user_id"]
        return {"user_id": user["user_id"], "role": user["role"]}

    def ok(data, status=200):
        return success(data, "Success", status)

    def error(code, message, details=None):
        return failure(_STATUS.get(code, 400), code, message, details)

    def make_audit(actor, action, entity_type, entity_id, details=None):
        full = DEMO_USERS.get(actor["user_id"], actor)
        return audit.entry(full, action, entity_type, entity_id, details).item

    def list_deliveries(status=None, volunteer_id=None, limit=50):
        items = repo.list_deliveries(volunteer_id)
        return [i for i in items if status is None or i["status"] == status][:limit]

    def find_delivery(allocation_id, request_id, depot_id):
        return next((d for d in repo.list_deliveries() if (d["allocation_id"], d["request_id"], d["depot_id"])
                     == (allocation_id, request_id, depot_id)), None)

    def idempotency_get(user_id, key):
        saved = store().get("idempotency", f"{user_id}#{key}")
        if not saved or saved["expires_at"] < time.time():
            return None
        return {"request_hash": saved["request_hash"], "response": saved["response"]}

    def create_delivery(delivery, audit_event, idem):
        record = {"idem_key": f"{idem['user_id']}#{idem['key']}", "request_hash": idem["request_hash"],
                  "response": idem["response"], "expires_at": int(time.time()) + 24 * 3600}
        try:
            store().transact([
                repo.new_delivery_put(delivery), repo.delivery_lock_put(delivery),
                Put("audit", audit_event, new=True),
                Put("idempotency", record, new=True, expired_before=int(time.time())),
            ])
        except TransactionFailed:
            raise RepoDuplicate() from None

    def update_delivery_status(delivery, expected_status, audit_event):
        try:
            store().transact([Put("deliveries", delivery, expect={"status": expected_status}),
                              Put("audit", audit_event, new=True)])
        except TransactionFailed:
            raise RepoConflict() from None

    def record_delivery_tx(delivery, expected_status, request_id, items, audit_event):
        request = repo.get_request(request_id)
        delivered = {i["resource_type"]: i["quantity"] for i in items}
        new_items = [{**i, "quantity_delivered": i["quantity_delivered"] + delivered.get(i["resource_type"], 0)}
                     for i in request["items"]]
        done = all(i["quantity_delivered"] >= i["quantity_requested"] for i in new_items)
        updated = {**request, "items": new_items, "version": request["version"] + 1, "updated_at": now(),
                   "status": "FULFILLED" if done else request["status"]}
        try:
            store().transact([Put("deliveries", delivery, expect={"status": expected_status}),
                              Put("requests", updated, expect={"version": request["version"]}),
                              Put("audit", audit_event, new=True)])
        except TransactionFailed as exc:
            raise (RepoConflict() if 0 in exc.failed else RepoStaleVersion()) from None

    return Deps(
        get_caller=get_caller, ok=ok, error=error, now=now, next_id=next_id, make_audit=make_audit,
        presign_get=lambda key: storage.view_url(key) if key else None,
        get_allocation=repo.get_allocation, get_request=repo.get_request,
        get_depot=lambda i: _depot(i, DEPOTS[i]) if i in DEPOTS else None,
        get_user=DEMO_USERS.get, get_delivery=repo.get_delivery, list_deliveries=list_deliveries,
        find_delivery=find_delivery, idempotency_get=idempotency_get,
        list_requests=repo.list_requests, list_inventory=repo.list_inventory, list_donations=repo.list_donations,
        list_depots=lambda: [_depot(i, d) for i, d in DEPOTS.items()],
        create_delivery=create_delivery, update_delivery_status=update_delivery_status,
        record_delivery_tx=record_delivery_tx,
    )
