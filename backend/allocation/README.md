# Allocation engine

The engine validates input, ranks requests, and allocates available stock from the nearest matching depots.

Run the CLI from `backend/`.

```sh
~/Desktop/warmlink/.venv/bin/python -m allocation.cli \
  --input allocation/sample/input.json \
  --mode GREEDY \
  --output allocation/sample/output.json
```

`--mode` optionally overrides the input's `solver_mode`. Omit `--output` to print JSON to standard output. The CLI reports input and execution errors on standard error and exits with a nonzero status.

`GREEDY` runs the baseline alone. `MILP` and `HYBRID` compute Greedy first and then try SciPy optimization using the same request scores. Use an environment with SciPy installed to run the optimizer. Set `config.milp_time_limit_seconds` in the input to override the five-second default. If there are no matching stocked items, the engine returns the Greedy result directly.

If SciPy cannot load, the solver times out or fails, or its result violates validation or falls below Greedy's objective beyond numerical tolerance, the engine returns Greedy with `fallback_used: true` and a `fallback_reason`.

The sample uses the approved requests and all nine inventory records from Section 11.4 of the architecture. It fixes the run time at 2026-12-18 12:00 UTC and uses approval times 6 to 48 hours earlier. The result allocates all three resource types from all three depots. It supplies 5 of the 15 blankets requested by `REQ-0001` and leaves 10 blankets and 10 winter clothing items unmet across the requests.

Run the tests from `backend/`.

```sh
PYTHONDONTWRITEBYTECODE=1 ~/Desktop/warmlink/.venv/bin/python -m pytest -q -p no:cacheprovider allocation/tests
```
