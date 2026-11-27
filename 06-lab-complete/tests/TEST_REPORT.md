# Day14 four-lane pytest results

Run from the `conger` worktree on 2026-11-27 using Python 3.12.2.
Only tests directories were edited; no app changes, commits, pushes, Docker,
real Redis, or changes to `check_production_ready.py`.

Setup:

```powershell
python -m venv 06-lab-complete/tests/.venv
& ./06-lab-complete/tests/.venv/Scripts/python.exe -m pip install -r 06-lab-complete/tests/requirements.txt
```

Exact executed commands (PowerShell; Tee-Object retains full output):

```powershell
& ./06-lab-complete/tests/.venv/Scripts/python.exe -m pytest 06-lab-complete/tests/test_api_contract.py -q --tb=long -p no:cacheprovider 2>&1 | Tee-Object -FilePath 06-lab-complete/tests/lane_A_output.txt
& ./06-lab-complete/tests/.venv/Scripts/python.exe -m pytest 06-lab-complete/tests/test_backend.py -q --tb=long -p no:cacheprovider 2>&1 | Tee-Object -FilePath 06-lab-complete/tests/lane_B_output.txt
& ./06-lab-complete/tests/.venv/Scripts/python.exe -m pytest ../lane-c-part7/06-lab-complete/benchmark-observability/tests/test_data_integrity.py -q --tb=long -p no:cacheprovider 2>&1 | Tee-Object -FilePath 06-lab-complete/tests/lane_C_output.txt
& ./06-lab-complete/tests/.venv/Scripts/python.exe -m pytest 06-lab-complete/tests/test_packaging.py -q --tb=long -p no:cacheprovider 2>&1 | Tee-Object -FilePath 06-lab-complete/tests/lane_D_output.txt
```

| Lane | Passed | Failed | Errors | Skipped | Duration |
| --- | ---: | ---: | ---: | ---: | ---: |
| A API contract | 13 | 0 | 0 | 0 | 1.77s |
| B backend | 6 | 0 | 0 | 0 | 1.74s |
| C data integrity, other worktree | 12 | 0 | 0 | 0 | 0.10s |
| D packaging | 7 | 0 | 0 | 0 | 0.21s |
| Total | 38 | 0 | 0 | 0 | |

Full failure output: none; every test passed on its first run. Full pytest
output is retained alongside this report in `lane_A_output.txt` through
`lane_D_output.txt`. A and B each emit one dependency deprecation warning:
Starlette uses the deprecated `anyio.abc.BlockingPortal` alias.

Real bugs found: none. Minimal app fixes: none required or applied.

## Coverage and limits

- A checks success, missing/wrong authentication, blank and malformed bodies,
  sanitised 422 responses, every Settings field overridden by environment,
  and source scans for literal secrets and nonempty secret environment defaults.
- B runs actual Redis Lua guards using fakeredis 2.41.0 with Lua support,
  checks 10/minute, retry headers and expiry, a $12 ledger against $10/month,
  an environment override of that monthly budget, two independently loaded
  FastAPI apps with separate clients sharing Redis counters, and health/readiness
  during Redis failure. Windows shutdown coverage uses the ASGI lifespan hook
  and verifies Redis close after a completed request; it does not claim an
  operating-system SIGTERM/draining subprocess test.
- C reads the other `lane-c-part7` worktree, recomputes passed/total from individual
  results, verifies category totals and accuracy at the report generator's
  documented rounding precision, v1 < v2, fixed v2 = 23/23, all four concurrency
  reports' percentile ordering/positive throughput, and both scaling stats CSVs.
  Internal consistency cannot prove files were never manually edited; proving
  provenance would require trusted reruns or signed raw evidence.
- D parses Docker instructions, YAML and TOML, checks runtime USER/HEALTHCHECK,
  compose services, secret patterns/config values, example key, and effective
  `.env` ignore matching. Static scans do not establish arbitrary secret absence
  or deployment runtime behavior.

Dependency requirements are in `tests/requirements.txt`; the local venv is
ignored by the repository's existing `.venv/` rule.
