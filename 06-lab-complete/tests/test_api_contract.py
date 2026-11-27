import ast
import re
from pathlib import Path

import pytest


def test_ask_success(api, headers):
    response = api[0].post('/ask', json={'question': ' hello '}, headers=headers)
    assert response.status_code == 200
    assert response.json() == {'question': 'hello', 'answer': 'A deterministic test answer'}


@pytest.mark.parametrize('headers', [{}, {'X-API-Key': 'wrong'}])
def test_unauthorized(api, headers):
    response = api[0].post('/ask', json={'question': 'hello'}, headers=headers)
    assert response.status_code == 401
    api[1].llm_ask.assert_not_called()


@pytest.mark.parametrize('body', [{}, {'question': ''}, {'question': ' \t\n'}, {'question': None}, {'question': 123}, {'question': []}, {'question': 'x' * 2001}])
def test_invalid_input(api, headers, body):
    response = api[0].post('/ask', json=body, headers=headers)
    assert response.status_code == 422
    assert 'detail' in response.json()
    assert not re.search(r'traceback|stack trace|File ".*\.py', response.text, re.I)
    api[1].llm_ask.assert_not_called()


def test_malformed_json(api, headers):
    response = api[0].post('/ask', content='{broken', headers={**headers, 'Content-Type': 'application/json'})
    assert response.status_code == 422
    assert 'traceback' not in response.text.lower()
    api[1].llm_ask.assert_not_called()


def test_settings_read_environment(monkeypatch):
    from app.config import Settings
    values = {'PORT': ('port', '9123', 9123), 'ENVIRONMENT': ('environment', 'test-stage', 'test-stage'), 'AGENT_API_KEY': ('agent_api_key', 'test-env-key', 'test-env-key'), 'REDIS_URL': ('redis_url', 'redis://test:6380/7', 'redis://test:6380/7'), 'RATE_LIMIT_PER_MINUTE': ('rate_limit_per_minute', '17', 17), 'DAILY_BUDGET_USD': ('daily_budget_usd', '3.25', 3.25)}
    for key, (_, value, _) in values.items():
        monkeypatch.setenv(key, value)
    settings = Settings()
    assert set(vars(settings)) == {field for field, _, _ in values.values()}
    for field, _, expected in values.values():
        assert getattr(settings, field) == expected


def test_no_hardcoded_secret_grep():
    root = Path(__file__).resolve().parents[1] / 'app'
    for path in root.glob('*.py'):
        source = path.read_text(encoding='utf-8')
        assert not re.search(r'\bsk-[A-Za-z0-9_-]{16,}', source), path
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'getenv' and node.args and isinstance(node.args[0], ast.Constant):
                if re.search(r'API_KEY|SECRET|PASSWORD|TOKEN', str(node.args[0].value)) and len(node.args) > 1:
                    assert isinstance(node.args[1], ast.Constant) and node.args[1].value in ('', None), path
            if isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    if isinstance(target, ast.Name) and re.search(r'api_key|secret|password|token', target.id, re.I):
                        assert not node.value.value, (path, target.id)
