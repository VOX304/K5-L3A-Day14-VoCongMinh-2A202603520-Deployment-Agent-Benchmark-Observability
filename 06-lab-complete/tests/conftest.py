"""Isolated module graphs and Redis clients sharing a fake Redis server."""
import importlib
import sys
from pathlib import Path
from unittest.mock import Mock

import fakeredis
import pytest
import redis

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))


@pytest.fixture
def app_factory(monkeypatch):
    monkeypatch.setenv('AGENT_API_KEY', 'test-only-api-key')
    monkeypatch.setenv('RATE_LIMIT_PER_MINUTE', '10')
    monkeypatch.setenv('MONTHLY_BUDGET_USD', '10')
    monkeypatch.delenv('DAILY_BUDGET_USD', raising=False)
    server = fakeredis.FakeServer()
    clients = []

    def build():
        for name in list(sys.modules):
            if name == 'app' or name.startswith('app.'):
                del sys.modules[name]
        client = fakeredis.FakeRedis(server=server, decode_responses=True)
        clients.append(client)
        monkeypatch.setattr(redis, 'from_url', lambda *a, **kw: client)
        module = importlib.import_module('app.main')
        module.llm_ask = Mock(return_value='A deterministic test answer')
        return module, client

    yield build, server
    for client in clients:
        client.close()


@pytest.fixture
def api(app_factory):
    from fastapi.testclient import TestClient
    module, redis_client = app_factory[0]()
    with TestClient(module.app) as client:
        yield client, module, redis_client


@pytest.fixture
def headers():
    return {'X-API-Key': 'test-only-api-key'}
