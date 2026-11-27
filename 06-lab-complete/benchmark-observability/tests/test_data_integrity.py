"""Check recorded evidence; these checks cannot establish report provenance."""
import csv
import json
import math
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'reports'


def report(name):
    return json.loads((REPORTS / name).read_text(encoding='utf-8'))


def test_v2_improves_accuracy():
    assert report('eval_v1.json')['accuracy'] < report('eval_v2.json')['accuracy']


def test_fixed_v2_is_perfect():
    result = report('eval_v2_fixed.json')
    assert result['accuracy'] == 1.0
    assert result['passed'] == result['total'] == 23


@pytest.mark.parametrize('name', ['eval_v1.json', 'eval_v2.json', 'eval_v2_fixed.json'])
def test_recomputed_accuracy(name):
    result = report(name)
    assert result['total'] == len(result['results'])
    assert result['passed'] == sum(row['passed'] for row in result['results'])
    assert 0 <= result['passed'] <= result['total']
    assert result['accuracy'] == round(result['passed'] / result['total'], 4)
    categories = result['by_category'].values()
    assert sum(row['total'] for row in categories) == result['total']
    assert sum(row['passed'] for row in categories) == result['passed']
    for row in categories:
        assert row['accuracy'] == round(row['passed'] / row['total'], 2)


LOAD_REPORTS = sorted(REPORTS.glob('load_v2_c*.json'))


def test_load_reports_present():
    assert {path.name for path in LOAD_REPORTS} >= {'load_v2_c1.json', 'load_v2_c10.json', 'load_v2_c50.json', 'load_v2_c100.json'}


@pytest.mark.parametrize('path', LOAD_REPORTS, ids=lambda path: path.name)
def test_load_latency_and_throughput(path):
    result = json.loads(path.read_text(encoding='utf-8'))
    latency = result['latency_ms']
    assert 0 <= latency['p50'] <= latency['p95'] <= latency['p99']
    assert math.isfinite(result['rps']) and result['rps'] > 0


@pytest.mark.parametrize('scale', [1, 3])
def test_scale_stats_csv(scale):
    path = ROOT / 'production' / 'benchmark-results' / f'scale_{scale}_stats.csv'
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        assert {'Name', 'Request Count', 'Requests/s'} <= set(reader.fieldnames)
        rows = list(reader)
    assert rows and all(None not in row and None not in row.values() for row in rows)
    aggregated = [row for row in rows if row['Name'] == 'Aggregated']
    assert len(aggregated) == 1
    assert int(aggregated[0]['Request Count']) > 0
    assert float(aggregated[0]['Requests/s']) > 0
