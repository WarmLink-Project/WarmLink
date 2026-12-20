from common.enums import Role


def _user(user_id: str, name: str, role: Role, organization: str | None = None) -> dict:
    return {"user_id": user_id, "name": name, "role": role.value,
            "organization": organization, "created_at": "2026-12-17T00:00:00Z"}


DEMO_USERS = {u["user_id"]: u for u in [
    _user("USR-1001", "Demo Requester 1", Role.REQUESTER),
    _user("USR-1002", "Demo Requester 2", Role.REQUESTER),
    _user("USR-2001", "Demo Donor", Role.DONOR),
    _user("USR-3001", "Demo NGO", Role.NGO, "WarmLink Demo NGO"),
    _user("USR-4001", "Demo Volunteer 1", Role.VOLUNTEER),
    _user("USR-4002", "Demo Volunteer 2", Role.VOLUNTEER),
]}
