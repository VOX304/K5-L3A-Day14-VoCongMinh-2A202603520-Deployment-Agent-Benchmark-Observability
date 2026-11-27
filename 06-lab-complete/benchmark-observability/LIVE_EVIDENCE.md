# Live observability evidence — Ticket 08

Run date: 2026-11-27 (Asia/Saigon). Isolated Compose project: `t08obs`.
Status: paused at coordinator request pending completion of T04; live chaos measurements not yet collected.

## Initial startup and interruption

- Copied `production/.env.example` to `production/.env`.
- First `docker compose up --build -d` failed with `failed to receive status: rpc error: code = Unavailable desc = error reading from server: EOF`.
- Retry completed successfully and created the seven project containers (including two agent replicas).
- At approximately 13:13 local time, Prometheus `/api/v1/targets` reported all three targets `up`: agents `172.21.0.5:8000`, `172.21.0.6:8000`, and Prometheus `localhost:9090`; all had empty `lastError`.
- Agent 1 was healthy; agent 2 was still health-starting at the captured `compose ps` check. Full healthy-state confirmation remains pending.
- Grafana API request failed because the connection closed unexpectedly; no dashboard load is claimed.
- Attempted 30-user, 5 users/second, 2-minute headless Locust run with `--only-summary` failed during container creation with Docker API `502 Bad Gateway`. No completed benchmark or request statistics exist from that attempt.
- Docker daemon restarted twice. Coordinator attributed this provisionally to memory pressure and requested serial execution after T04.
- `docker compose -p t08obs down` completed successfully when instructed to pause. No other project's containers or images were stopped or removed by this worker.

## Promtool

First invocation was interrupted by Docker (`error waiting for container: unexpected EOF`, exit 1). Retried invocation completed with exit 0:

```text
Processing test file: /p/alert_rules_test.yml
  SUCCESS
```

Command (PowerShell, from production):

```powershell
docker run --rm --label com.docker.compose.project=t08obs -v "${PWD}/prometheus:/p" --entrypoint promtool prom/prometheus:v3.16.0 test rules /p/alert_rules_test.yml
```

## Outstanding measurements

Baseline Locust run, Grafana dashboard verification, Jaeger service verification, A/B/C/D alert timings, optional E, and correlated slow/error traces remain pending. No alert latency or trace values have been inferred or fabricated.

## Captured trace 6365f8fe66e18fbb0fc9b93adf5413e7

Jaeger API: http://localhost:16686/api/v3/traces/6365f8fe66e18fbb0fc9b93adf5413e7

[
    {
        "name":  "agent.retrieve_context",
        "duration_ms":  22.359602,
        "status":  {

                   }
    },
    {
        "name":  "chat mock-llm-small",
        "duration_ms":  1667.771349,
        "status":  {

                   }
    },
    {
        "name":  "agent.run",
        "duration_ms":  1690.405638,
        "status":  {

                   }
    },
    {
        "name":  "POST /ask",
        "duration_ms":  1694.096949,
        "status":  {

                   }
    }
]
{"ts": "2026-11-27T06:21:10.070939+00:00", "level": "INFO", "service": "observable-agent", "instance": "f4a39a998888", "event": "llm_call", "trace_id": "6365f8fe66e18fbb0fc9b93adf5413e7", "span_id": "e34a4c625960c4a5", "request_id": "b22afaf935a6", "model": "mock-llm-small", "agent_version": "v2", "input_tokens": 73, "output_tokens": 35, "cost_usd": 3.2e-05, "llm_ms": 1667.9}
{"ts": "2026-11-27T06:21:10.071455+00:00", "level": "INFO", "service": "observable-agent", "instance": "f4a39a998888", "event": "http_request", "trace_id": "6365f8fe66e18fbb0fc9b93adf5413e7", "span_id": "e34a4c625960c4a5", "request_id": "b22afaf935a6", "method": "POST", "route": "/ask", "status": 200, "ms": 1693.3}

## Captured trace 00ee57746f1a17741e62350fa92ee0f3

Jaeger API: http://localhost:16686/api/v3/traces/00ee57746f1a17741e62350fa92ee0f3

[
    {
        "name":  "agent.retrieve_context",
        "duration_ms":  19.421077,
        "status":  {

                   }
    },
    {
        "name":  "chat mock-llm-small",
        "duration_ms":  73.812019,
        "status":  {
                       "message":  "LLMError: Upstream LLM error: 503 Service Unavailable (mock)",
                       "code":  2
                   }
    },
    {
        "name":  "agent.run",
        "duration_ms":  96.854794,
        "status":  {
                       "message":  "LLMError: Upstream LLM error: 503 Service Unavailable (mock)",
                       "code":  2
                   }
    },
    {
        "name":  "POST /ask",
        "duration_ms":  98.849398,
        "status":  {
                       "code":  2
                   }
    }
]
{"ts": "2026-11-27T06:19:45.813248+00:00", "level": "INFO", "service": "observable-agent", "instance": "0eb1d4e040cc", "event": "llm_error", "trace_id": "00ee57746f1a17741e62350fa92ee0f3", "span_id": "fb70a08af63ff9e1", "request_id": "e83ff23f73f0", "error": "Upstream LLM error: 503 Service Unavailable (mock)"}
{"ts": "2026-11-27T06:19:45.813617+00:00", "level": "INFO", "service": "observable-agent", "instance": "0eb1d4e040cc", "event": "http_request", "trace_id": "00ee57746f1a17741e62350fa92ee0f3", "span_id": "fb70a08af63ff9e1", "request_id": "e83ff23f73f0", "method": "POST", "route": "/ask", "status": 503, "ms": 98.2}

## Resumed stack verification and baseline

Coordinator authorized resuming after T04 finished. Existing built image reused with `COMPOSE_PROJECT_NAME=t08obs docker compose up -d`; no concurrent Compose operations were used.

- Both agent replicas reached Docker `healthy`.
- Prometheus targets `172.19.0.5:8000`, `172.19.0.6:8000`, and `localhost:9090` were all `up` with empty errors.
- Grafana `/api/dashboards/uid/day14-agent-overview` returned the provisioned dashboard with 19 panel entries; `/d/day14-agent-overview` returned HTTP 200. This is HTTP/API verification, not visual browser verification.
- Jaeger `/api/v3/services` returned `observable-agent` and `jaeger`. In Jaeger 2.23.0, the README's `/api/services` and `/api/traces` returned HTTP 404. Trace evidence above uses working `/api/v3/traces` endpoints.
- The slow trace was located by service name, `query.duration_min=1s`, and an explicit UTC search interval; the error trace was retrieved by the trace ID in the `llm_error` log. Span durations are calculated from returned end/start nanoseconds, divided by 1,000,000.

Headless command (executed inside the existing Locust container to avoid an extra container):

```text
docker compose exec -T locust locust -f /mnt/locust/locustfile.py --host http://nginx --headless -u 30 -r 5 -t 2m --only-summary
```

Run: 06:19:40.973–06:21:40.758 UTC. Exit 1 reflects 31 mock HTTP 503 responses, not startup failure.

| Metric | /ask | /health | Aggregate |
|---|---:|---:|---:|
| Requests | 2194 | 223 | 2417 |
| Failures | 31 (1.41%) | 0 | 31 (1.28%) |
| Requests/s | 18.32 | 1.86 | 20.18 |
| Average ms | 242 | 3 | 220 |
| Median ms | 190 | 3 | 190 |
| p95 ms (Locust approximate) | 230 | 6 | 230 |
| p99 ms (Locust approximate) | 1700 | 10 | 1700 |
| Maximum ms | 1749 | 37 | 1749 |

## Chaos timing method

After the headless baseline finished, the existing Locust web process was started with POST `/swarm`, `user_count=30`, `spawn_rate=5`, `host=http://nginx`, to maintain load across Compose agent recreations. Timings start immediately before writing the changed `.env` (or pausing the agent), include `docker compose up -d` time, and end at the first poll of Prometheus `/api/v1/alerts` reporting the named alert as `firing`. Poll interval: 2 seconds plus HTTP overhead. The observation is bounded by the polling interval, not an exact internal transition timestamp. Each environment experiment resets `.env` from `.env.example` and reapplies it afterward.

## Chaos A
A: MOCK_ERROR_RATE=0.2; changed UTC 2026-11-27T06:21:59.1070726+00:00; observed firing at 88.762 seconds; activeAt=2026-11-27T06:22:22.401817116Z; value=2.052024286824413e-01.

