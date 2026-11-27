from unittest.mock import Mock

from fastapi.testclient import TestClient


def ask(client, headers):
    return client.post('/ask', json={'question': 'hello'}, headers=headers)


def test_rate_limit_ten_per_minute(api, headers):
    client, module, redis = api
    assert [ask(client, headers).status_code for _ in range(10)] == [200] * 10
    response = ask(client, headers)
    assert response.status_code == 429
    assert 1 <= int(response.headers['Retry-After']) <= 60
    assert module.llm_ask.call_count == 10
    keys = redis.keys('rate_limit:*')
    assert len(keys) == 1 and 0 < redis.ttl(keys[0]) <= 60
    # Move existing entries beyond the 60-second window, without a real sleep.
    for member in redis.zrange(keys[0], 0, -1):
        redis.zadd(keys[0], {member: redis.time()[0] - 61})
    assert ask(client, headers).status_code == 200


def test_monthly_budget_over_ten_dollars(api, headers):
    from app.cost_guard import record_cost
    client, module, redis = api
    # 20M output tokens cost $12, recorded through the real ledger code.
    assert record_cost(0, 20_000_000) == 12
    response = ask(client, headers)
    assert response.status_code == 402
    module.llm_ask.assert_not_called()
    assert len(redis.keys('cost:*')) == 1


def test_monthly_budget_from_environment(api, headers, monkeypatch):
    from app.cost_guard import record_cost
    monkeypatch.setenv('MONTHLY_BUDGET_USD', '0.01')
    record_cost(0, 20_000)
    assert ask(api[0], headers).status_code == 402


def test_two_instances_share_rate_and_cost(app_factory, headers):
    first, first_redis = app_factory[0]()
    second, second_redis = app_factory[0]()
    assert first.app is not second.app and first_redis is not second_redis
    with TestClient(first.app) as a, TestClient(second.app) as b:
        assert [ask(a, headers).status_code for _ in range(5)] == [200] * 5
        assert [ask(b, headers).status_code for _ in range(5)] == [200] * 5
        assert ask(a, headers).status_code == ask(b, headers).status_code == 429
        cost_key, = first_redis.keys('cost:*')
        assert int(second_redis.get(cost_key)) > 0
        first.record_cost(0, 20_000_000)
        for key in first_redis.keys('rate_limit:*'):
            first_redis.delete(key)
        assert ask(b, headers).status_code == 402


def test_health_and_ready_when_redis_unavailable(app_factory):
    module, _ = app_factory[0]()
    with TestClient(module.app) as client:
        assert client.get('/health').status_code == 200
        assert client.get('/ready').status_code == 200
        app_factory[1].connected = False
        assert client.get('/health').status_code == 200
        assert client.get('/ready').status_code == 503


def test_lifespan_graceful_shutdown(app_factory, monkeypatch, headers):
    # Windows does not provide POSIX SIGTERM semantics; exercise Uvicorn's
    # shutdown target (the ASGI lifespan hook) instead.
    module, redis = app_factory[0]()
    close = Mock(wraps=redis.close)
    monkeypatch.setattr(redis, 'close', close)
    with TestClient(module.app) as client:
        assert ask(client, headers).status_code == 200
        close.assert_not_called()
    close.assert_called_once_with()
