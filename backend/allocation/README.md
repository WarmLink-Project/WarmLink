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

## Greedy and MILP on the fixed demo

Both runs used `allocation/sample/input.json` with the same fixed timestamp and settings. Only the solver mode changed. Both results passed output-schema, stock, and demand validation, and the objective was recomputed from the allocation lines. MILP completed without fallback. The Greedy result matched the checked-in sample output.

| Metric | Greedy | MILP |
| --- | ---: | ---: |
| Objective value | 12,533.54 | 12,535.92 |
| Blankets allocated / unmet | 90 / 10 | 90 / 10 |
| Winter clothes allocated / unmet | 50 / 10 | 50 / 10 |
| Food allocated / unmet | 64 / 0 | 64 / 0 |
| Quantity-weighted distance (unit-km) | 2,579.61 | 2,460.51 |
| Quantity-weighted mean distance (km per allocated unit) | 12.645 | 12.061 |
| First engine call (ms) | 3.22 | 383.59 |
| Median of 30 subsequent engine calls (ms) | 1.91 | 6.05 |

Quantity-weighted distance sums quantity × Haversine distance from the supplying depot to the request for each allocation line. It measures straight-line distance and does not model routes or combined deliveries. Both solvers allocated 204 units and left the same demand unmet for the same requests. MILP improved the objective by 2.38 points (0.019%) and reduced weighted distance by 119.10 unit-km (4.62%) on this dataset.

Timings are local wall-clock measurements on arm64 macOS with Python 3.12.16 and SciPy 1.18.1. They measure `run_allocation` including validation and the Greedy baseline in MILP mode, with JSON file I/O outside the timed region. The first MILP call includes SciPy's lazy import. These timings describe this run and do not estimate Lambda latency.

The [two-request regression test](tests/test_milp.py) isolates a case where depot choice matters. Each request needs one blanket and each depot holds one. Greedy gives the higher-priority request its nearest depot, leaving the lower-priority request with the farther depot. MILP swaps the assignments, fulfils both requests, and reduces the combined straight-line distance from 44.48 to 22.24 unit-km. The objective improves by about 0.445 points.
