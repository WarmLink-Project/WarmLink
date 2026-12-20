#!/usr/bin/env python3
"""Seed the WarmLink demo dataset (architecture section 11.4). Owner: Maps-Ops (Backend reviews table shapes).

Examples
  python scripts/seed_demo_data.py --dry-run                      # build and check, write nothing
  python scripts/seed_demo_data.py                                # seed the dev stack (table names from env vars)
  python scripts/seed_demo_data.py --reset --yes                  # wipe all tables, then seed
  python scripts/seed_demo_data.py --with-deliveries              # demo profile: allocation, deliveries in every status
  python scripts/seed_demo_data.py --export-fixtures frontend/src/maps/fixtures   # regenerate the map fixtures

Table names come from REQUESTS_TABLE, DONATIONS_TABLE, INVENTORY_TABLE, ALLOCATIONS_TABLE, DELIVERIES_TABLE,
AUDIT_TABLE, IDEMPOTENCY_TABLE and COUNTERS_TABLE. All data written is DEMO DATA.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from operations import demo_data, map_handler, seed_store  # noqa: E402

FIXTURE_NOW = datetime(2026, 12, 18, 12, 0, 0)   # fixed so exported fixtures never change between runs


def export_fixtures(out_dir: Path) -> list[Path]:
    """Writes the frontend map fixtures from the same builder the seed uses, so IDs and coordinates always agree."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, with_deliveries in (("map.markers.demo.json", False), ("map.markers.with-deliveries.demo.json", True)):
        ds = demo_data.build_dataset(FIXTURE_NOW, with_deliveries)
        markers = map_handler.build_markers("NGO", demo_data.NGO_ID, ds.tables["requests"], demo_data.depot_records(),
                                            ds.tables["deliveries"])
        path = out_dir / name
        path.write_text(json.dumps({"_note": demo_data.DEMO_NOTE, "markers": markers}, indent=2) + "\n")
        written.append(path)
    ds = demo_data.build_dataset(FIXTURE_NOW, True)
    delivery = next(d for d in ds.tables["deliveries"] if d["delivery_id"] == "DEL-0002")   # the IN_TRANSIT one
    path = out_dir / "delivery.demo.json"
    path.write_text(json.dumps({"_note": demo_data.DEMO_NOTE, **delivery}, indent=2) + "\n")
    written.append(path)
    return written


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--reset", action="store_true", help="wipe every WarmLink table first (needs --yes)")
    p.add_argument("--yes", action="store_true", help="confirm destructive actions")
    p.add_argument("--with-deliveries", action="store_true", help="demo profile: committed allocation, 7 deliveries, donations, audit trail")
    p.add_argument("--dry-run", action="store_true", help="use an in-memory store; write nothing")
    p.add_argument("--now", help="ISO-8601 UTC time to seed relative to (default: current time)")
    p.add_argument("--export-fixtures", metavar="DIR", help="write frontend map fixtures to DIR and exit")
    args = p.parse_args(argv)

    try:
        if args.export_fixtures:
            for path in export_fixtures(Path(args.export_fixtures)):
                print("wrote", path)
            return 0

        now = datetime.fromisoformat(args.now.replace("Z", "")) if args.now else datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
        dataset = demo_data.build_dataset(now, args.with_deliveries)
        if args.dry_run:
            store = seed_store.MemoryStore()
        else:
            store = seed_store.connect()
            if args.reset:
                seed_store.guard_reset(store.names, args.yes)
        print("Target:", store.describe())
        print("Profile:", "with-deliveries (demo)" if args.with_deliveries else "default (section 11.4)")
        report = seed_store.seed(dataset, store, reset=args.reset, log=print)
        print("Counters ensured:", report["counters"])
        print("Done." + (" (dry run: nothing was written)" if args.dry_run else ""))
        return 0
    except seed_store.SeedError as err:
        print("error:", err, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
