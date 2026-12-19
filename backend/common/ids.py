from common.store import store


def next_id(prefix: str) -> str:
    """next_id("REQ") -> "REQ-0001". Numbers may have gaps after a failed write."""
    return f"{prefix}-{store().next_number(prefix):04d}"
