# Benchmark & Observability Report - Day 14

**Name:** [TODO-HUMAN: confirm report author]
**Run date:** [TODO-HUMAN: supply actual benchmark run dates; these artifacts have no run timestamps]
**Environment:** [TODO-HUMAN: record host specifications, Docker resource limits and exact runtime configuration]

This report follows `06-lab-complete/benchmark-observability/BENCHMARK_REPORT_TEMPLATE.md`. All measured values come from `06-lab-complete/benchmark-observability/reports/*.json` and `06-lab-complete/benchmark-observability/production/benchmark-results/scale_1_stats.csv` and `scale_3_stats.csv`. Live evidence is explicitly pending. Scenario labels come from the supplied filenames and template; they are not proof of the runtime configuration.

## 1. Agent SLO

| SLI | SLO | Reason |
|---|---|---|
| p95 latency `/ask` | < 500 ms | Bound the slow-request experience; threshold recorded in load JSON `slo.p95_ms`. |
| Error rate `/ask` | < 2% | Limit failed requests; threshold recorded in `slo.error_rate`. |
| Golden-dataset accuracy | >= 80% | Recorded evaluation quality gate `quality_gate.min_accuracy`. |

Load SLO requires both strict inequalities. Quality-gate results below are copied from each evaluation's recorded gate.

## 2. Performance benchmark (develop, `load_test.py`)

### 2.1 Concurrency vs latency (agent v2)

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---|---|---|---|---|---|---|
| 1 | 3.49 | 201.1 | 1673.3 | 1723.5 | 1.50% | FAIL |
| 10 | 34.65 | 188.1 | 493.4 | 1692.1 | 1.00% | PASS |
| 50 | 65.76 | 243.9 | 730.5 | 1826.2 | 0.50% | FAIL |
| 100 | 37.05 | 1138.7 | 4285.5 | 4483.6 | 1.50% | FAIL |

Source: `reports/load_v2_c1.json`, `load_v2_c10.json`, `load_v2_c50.json`, `load_v2_c100.json`. Each run contains 200 requests. Error percentages are `error_rate * 100`; SLO is recomputed using the recorded thresholds.

Throughput is not linear: it rises from 3.49 to 34.65 to 65.76 RPS, then drops to 37.05 RPS at the highest concurrency. Only concurrency 10 passes both targets; every run passes the error target. Queueing or shared-resource contention is consistent with the high-concurrency latency increase, but these summaries cannot isolate the cause. The slow tail also makes the lowest-concurrency run fail, so latency does not simply increase with concurrency. Repeated longer runs would be needed to separate load effects from sampling and host variability.

### 2.2 Tail latency

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| 0 | 365.8 | 763.3 | 853.3 |
| 0.03 | 261.2 | 515.1 | 1718.2 |
| 0.1 | 385.3 | 1702.6 | 1724.1 |

Source mapping: `load_v2_slow0.json`, `load_v2_slow003.json`, `load_v2_slow01.json`, respectively. Each records concurrency 20 and 200 requests. The slow-rate settings are filename labels, not fields recorded inside these JSON files.

p99 exposes rare slow requests most clearly: it increases from 853.3 to 1718.2 ms even while average latency falls from 365.8 to 261.2 ms. At the highest slow rate, p95 rises to 1702.6 ms while average remains 385.3 ms. The nonmonotonic average and p95 across the first runs show that this is not a perfectly controlled latency curve. Average alone hides poor tail experiences and should not be the sole SLO.

## 3. Quality benchmark (develop, `eval/run_eval.py`)

| Metric | Agent v1 | Agent v2 | Agent v2 (fixed KB) |
|---|---|---|---|
| Accuracy | 4.35% | 91.30% | 100.00% |
| Correct / total | 1/23 | 21/23 | 23/23 |
| Avg tokens / question | 56.9 | 108.8 | 113.5 |
| Total cost (USD) | 0.000401 | 0.000758 | 0.000789 |
| Cost / correct (USD) | 0.00040095 | 0.00003607 | 0.00003430 |
| p50 (ms) | 168.1 | 201.4 | 202.5 |
| p95 (ms) | 202.6 | 1701.7 | 217.8 |
| Quality gate | FAIL | PASS | PASS |

Source: `eval_v1.json`, `eval_v2.json`, `eval_v2_fixed.json`. Accuracy uses the recorded rounded `accuracy` field multiplied by 100, rather than silently substituting an unrounded passed/total calculation. Cost per correct is copied from `cost_per_correct_usd`; total cost is separately rounded in the source, so dividing that displayed total by the correct count may differ slightly.

**Initial v2 failures and observed correction:**

| ID | Missing keywords in initial v2 | Evidence in fixed evaluation |
|---|---|---|
| security-02 | `token`, `hết hạn`, `chữ ký` | Fixed answer describes a signed JWT token with expiration; passes with no missing keywords. |
| scaling-03 | `cpu`, `memory`, `custom metrics` | Fixed answer describes HPA scaling using CPU, memory and custom metrics; passes with no missing keywords. |

The evaluation files establish the corrected answer content, not the exact KB patch history. [TODO-HUMAN: attach the actual KB diff or edit description if required.]

v2 increases accuracy and token consumption relative to v1, but reduces cost per correct answer substantially. The fixed evaluation achieves 100.00% accuracy with a slightly higher total cost and lower cost per correct than initial v2. Initial v2 has a much slower measured p95 than the fixed run; these small evaluations do not prove that the KB correction caused the latency improvement. Tail sampling and runtime conditions must also be considered.

## 4. Observability stack (production)

### 4.1 Screenshots

- [TODO-HUMAN: attach Grafana dashboard under load showing Golden Signals, with capture time and scenario.]
- [TODO-HUMAN: attach a slow Jaeger trace showing the dominant span.]
- [TODO-HUMAN: attach an error Jaeger trace with an exception event.]
- [TODO-HUMAN: attach Prometheus Alerts showing an alert actually firing.]

### 4.2 Chaos experiments

The scenario settings below are prescribed experiments from the template, not measured results. No firing event or timing is established by the supplied benchmark artifacts.

| Scenario | Change | Alert firing | Change-to-firing time | Most informative panel |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2` | [TODO-HUMAN: observe actual alert] | [TODO-HUMAN: measure elapsed time] | [TODO-HUMAN: capture affected panel] |
| B | `MOCK_SLOW_RATE=0.3` | [TODO-HUMAN: observe actual alert] | [TODO-HUMAN: measure elapsed time] | [TODO-HUMAN: capture affected panel] |
| C | `LLM_MODEL=mock-llm-large` | [TODO-HUMAN: observe actual alert] | [TODO-HUMAN: measure elapsed time] | [TODO-HUMAN: capture affected panel] |
| D | Pause an instance with `docker pause` | [TODO-HUMAN: observe actual alert] | [TODO-HUMAN: measure elapsed time] | [TODO-HUMAN: capture affected panel] |
| E | `AGENT_VERSION=v1` | [TODO-HUMAN: verify whether any alert fires] | [TODO-HUMAN: record observation window and firing time if applicable] | [TODO-HUMAN: capture quality and operational panels] |

If experiment E produces no operational alert, detect this kind of semantic regression with scheduled golden-dataset evaluations, version-labelled quality metrics, canary comparisons and sampled answer review. Successful HTTP responses and acceptable latency do not establish answer correctness. The recorded v1 evaluation demonstrates the quality risk, but does not establish production alert behavior.

### 4.3 Trace debugging

- `trace_id`: [TODO-HUMAN: select and copy an actual slow trace ID]
- Total duration: [TODO-HUMAN: copy actual trace duration in ms]
- Dominant span: [TODO-HUMAN: copy span name, duration and computed share of total]
- Correlated log: [TODO-HUMAN: paste actual log entry matched by that trace ID]

## 5. Scaling benchmark (production, Locust headless)

The template prescribes 100 users over 2 minutes; the supplied stats snapshots do not certify those invocation settings. [TODO-HUMAN: attach the exact Locust command and run timestamps.]

Both overall Locust traffic and the `/ask` endpoint are shown so health checks do not obscure agent latency. RPS is rounded to six decimal places. Failures are counts, and failure rate is `Failure Count / Request Count * 100`, rounded to four decimal places.

| Instances | Scope | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures | Requests | Failure rate |
|---|---|---|---|---|---|---|---|---|
| 1 | Aggregated | 63.814812 | 200 | 660 | 1700 | 66 | 7610 | 0.8673% |
| 1 | /ask | 58.297053 | 200 | 740 | 1700 | 66 | 6952 | 0.9494% |
| 3 | Aggregated | 66.108621 | 190 | 230 | 1700 | 83 | 7904 | 1.0501% |
| 3 | /ask | 59.701839 | 190 | 240 | 1700 | 83 | 7138 | 1.1628% |

Scaling improves aggregate p95 from 660 to 230 ms and `/ask` p95 from 740 to 240 ms. Aggregate RPS increases only from 63.814812 to 66.108621; `/ask` RPS increases from 58.297053 to 59.701839. Both scopes retain p99 of 1700 ms. The `/ask` error rates remain below the error SLO, while only the scaled `/ask` p95 meets the latency SLO.

The remaining tail bottleneck is consistent with LLM latency: replicas can reduce application queueing and contention, but cannot shorten an individual slow downstream LLM call. This explains why p95 can improve without a corresponding p99 improvement. These aggregate snapshots support that interpretation but cannot prove span attribution or establish a throughput ceiling; client pacing and concurrency can also limit observed RPS. [TODO-HUMAN: confirm the LLM span dominates a representative slow trace, and capture saturation/client-load metrics.]

## 6. Conclusions

- Tail percentiles reveal degraded experiences that average latency can hide.
- Answer quality must be evaluated separately from availability, latency and raw token cost; cost per correct answer makes that trade-off visible.
- Scaling can relieve queueing while downstream LLM latency persists, so traces are needed to locate the remaining delay.

For production, add version-labelled quality regression monitoring, LLM latency/error/rate-limit metrics, token and spend budgets, queue depth and in-flight request metrics, and dependency-specific timeout alerts. Tune alert windows from real traffic and test their firing and recovery behavior.

## Reproducible number check

Run `python 06-lab-complete/benchmark-observability/check_report_numbers.py` from the repository root. The checker reads JSON explicitly as UTF-8 and CSV from the original source paths, verifies complete table rows (including SLO status), and checks the recorded threshold values. It validates numerical transcription, not missing live-stack evidence.
