"""Run the allocation engine on a local JSON payload."""

import argparse
import json
from pathlib import Path

from allocation.engine import AllocationInputError, run_allocation
from common.enums import SolverMode


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="allocation input JSON file")
    parser.add_argument("--mode", choices=[mode.value for mode in SolverMode],
                        help="override the input solver mode (currently runs Greedy)")
    parser.add_argument("--output", type=Path, help="write result JSON to this file instead of stdout")
    args = parser.parse_args()

    try:
        payload = json.loads(args.input.read_text(encoding="utf-8"))
        if args.mode is not None and isinstance(payload, dict):
            payload["solver_mode"] = args.mode
        result = run_allocation(payload)
        output = json.dumps(result, indent=2, allow_nan=False)
        if args.output is None:
            print(output)
        else:
            args.output.write_text(output + "\n", encoding="utf-8")
    except AllocationInputError as exc:
        parser.exit(1, f"Invalid allocation input: {json.dumps(exc.args[0])}\n")
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"Allocation failed: {exc}\n")


if __name__ == "__main__":
    main()
