# Allocation engine

The engine validates input, ranks requests, and allocates available stock from the nearest matching depots. It currently runs Greedy for every supported solver mode and reports `solver_used: GREEDY` with `fallback_used: false`.

Run the CLI from `backend/`.

```sh
~/Desktop/warmlink/.venv/bin/python -m allocation.cli \
  --input allocation/sample/input.json \
  --mode GREEDY \
  --output allocation/sample/output.json
```

`--mode` optionally overrides the input's `solver_mode`. Omit `--output` to print JSON to standard output. The CLI reports input and execution errors on standard error and exits with a nonzero status.

The sample uses the approved requests and all nine inventory records from Section 11.4 of the architecture. It fixes the run time at 2026-12-18 12:00 UTC and uses approval times 6 to 48 hours earlier. The result allocates all three resource types from all three depots. It supplies 5 of the 15 blankets requested by `REQ-0001` and leaves 10 blankets and 10 winter clothing items unmet across the requests.

Run the tests from `backend/`.

```sh
PYTHONDONTWRITEBYTECODE=1 ~/Desktop/warmlink/.venv/bin/python -m pytest -q -p no:cacheprovider allocation/tests
```
