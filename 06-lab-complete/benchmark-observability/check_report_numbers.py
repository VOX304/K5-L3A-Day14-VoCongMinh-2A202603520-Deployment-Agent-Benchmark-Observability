"""Check report table rows against the original UTF-8 benchmark artifacts."""
import csv
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
REPORT = BASE.parents[1] / "BENCHMARK_REPORT.md"


def read_json(name):
    return json.loads((BASE / "reports" / f"{name}.json").read_text(encoding="utf-8"))


def row(values):
    return "| " + " | ".join(map(str, values)) + " |"


def expected_rows():
    for concurrency in (1, 10, 50, 100):
        d = read_json(f"load_v2_c{concurrency}")
        passed = (d["latency_ms"]["p95"] < d["slo"]["p95_ms"]
                  and d["error_rate"] < d["slo"]["error_rate"])
        yield row([d["concurrency"], f'{d["rps"]:.2f}',
                   *[f'{d["latency_ms"][k]:.1f}' for k in ("p50", "p95", "p99")],
                   f'{d["error_rate"] * 100:.2f}%', "PASS" if passed else "FAIL"])
    for suffix, rate in (("0", "0"), ("003", "0.03"), ("01", "0.1")):
        d = read_json(f"load_v2_slow{suffix}")
        yield row([rate, *[f'{d["latency_ms"][k]:.1f}' for k in ("avg", "p95", "p99")]])
    evaluations = [read_json(f"eval_{v}") for v in ("v1", "v2", "v2_fixed")]
    for label, render in (
        ("Accuracy", lambda d: f'{d["accuracy"] * 100:.2f}%'),
        ("Correct / total", lambda d: f'{d["passed"]}/{d["total"]}'),
        ("Avg tokens / question", lambda d: f'{d["avg_tokens"]:.1f}'),
        ("Total cost (USD)", lambda d: f'{d["total_cost_usd"]:.6f}'),
        ("Cost / correct (USD)", lambda d: f'{d["cost_per_correct_usd"]:.8f}'),
        ("p50 (ms)", lambda d: f'{d["latency_ms"]["p50"]:.1f}'),
        ("p95 (ms)", lambda d: f'{d["latency_ms"]["p95"]:.1f}'),
        ("Quality gate", lambda d: "PASS" if d["quality_gate"]["passed"] else "FAIL"),
    ):
        yield row([label, *[render(d) for d in evaluations]])
    for instances in (1, 3):
        path = BASE / "production" / "benchmark-results" / f"scale_{instances}_stats.csv"
        with path.open(encoding="utf-8", newline="") as source:
            records = list(csv.DictReader(source))
        for name in ("Aggregated", "/ask"):
            d = next(r for r in records if r["Name"] == name)
            yield row([instances, name, f'{float(d["Requests/s"]):.6f}',
                       d["50%"], d["95%"], d["99%"], d["Failure Count"],
                       d["Request Count"],
                       f'{int(d["Failure Count"]) / int(d["Request Count"]) * 100:.4f}%'])


def main():
    report = REPORT.read_text(encoding="utf-8")
    rows = list(expected_rows())
    for expected in rows:
        assert expected in report, f"Missing or mismatched report row: {expected}"
    slo = read_json("load_v2_c1")["slo"]
    assert f'< {slo["p95_ms"]} ms' in report
    assert f'< {slo["error_rate"] * 100:g}%' in report
    gate = read_json("eval_v1")["quality_gate"]["min_accuracy"]
    assert f'>= {gate * 100:g}%' in report
    print(f"PASS: {len(rows)} data rows and SLO/quality thresholds match source JSON/CSV files.")


if __name__ == "__main__":
    main()
