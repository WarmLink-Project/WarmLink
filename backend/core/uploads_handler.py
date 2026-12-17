"""POST /uploads/presign (section 7.3)."""
import uuid

from common.auth import require_roles
from common.enums import Role
from common.errors import Forbidden
from common.responses import success
from common.storage import UPLOAD_SECONDS, upload_post
from common.validation import parse_body

EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
PURPOSES = {"REQUEST_EVIDENCE": (Role.REQUESTER, "evidence"), "DELIVERY_PROOF": (Role.VOLUNTEER, "proof")}
SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["purpose", "content_type", "file_name"],
    "properties": {"purpose": {"enum": list(PURPOSES)}, "content_type": {"enum": list(EXTENSIONS)},
                   "file_name": {"type": "string", "minLength": 1, "maxLength": 200}},
}


@require_roles(Role.REQUESTER, Role.VOLUNTEER)
def presign(event, user):
    body = parse_body(event, SCHEMA)
    role, folder = PURPOSES[body["purpose"]]
    if user["role"] != role:
        raise Forbidden("Your role cannot upload for this purpose")
    # The client's file name is never used in the key.
    key = f"{folder}/{user['user_id']}/{uuid.uuid4().hex}.{EXTENSIONS[body['content_type']]}"
    post = upload_post(key, body["content_type"])
    return success({"upload_url": post["url"], "fields": post["fields"], "s3_key": key,
                    "expires_in": UPLOAD_SECONDS})


ROUTES = {"POST /api/v1/uploads/presign": presign}
