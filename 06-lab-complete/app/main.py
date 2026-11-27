"""Production agent with shared Redis guards and JSON request logging."""
import json
import logging
import math
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from redis.exceptions import RedisError
from starlette.concurrency import run_in_threadpool

from app.auth import verify_api_key
from app.cost_guard import check_budget, record_cost
from app.rate_limiter import check_rate_limit
from app.redis_client import r, redis_healthy
from utils.mock_llm import ask as llm_ask


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {'ts': datetime.now(timezone.utc).isoformat(),
                 'lvl': record.levelname, 'event': record.getMessage()}
        entry.update(getattr(record, 'fields', {}))
        return json.dumps(entry, ensure_ascii=True)


handler = logging.StreamHandler()
handler.setFormatter(JsonFormatter())
logger = logging.getLogger(__name__)
logger.handlers = [handler]
logger.setLevel(logging.INFO)
logger.propagate = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info('startup')
    try:
        yield
    finally:
        # Uvicorn owns SIGTERM, stops accepting, and drains in-flight requests
        # before invoking lifespan teardown. Never replace its signal handler.
        logger.info('shutdown', extra={'fields': {'reason': 'server shutdown / SIGTERM'}})
        await run_in_threadpool(r.close)
        logger.info('shutdown_complete')


app = FastAPI(title="Production AI Agent", lifespan=lifespan)


@app.middleware('http')
async def log_request(request: Request, call_next):
    started = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        logger.info('request', extra={'fields': {
            'method': request.method, 'path': request.url.path, 'status': status,
            'ms': round((time.perf_counter() - started) * 1000, 3)}})


class AskRequest(BaseModel):
    question: str = Field(..., strict=True, min_length=1, max_length=2000)

    @field_validator("question")
    @classmethod
    def nonblank_question(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Question must contain non-whitespace characters")
        return value


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    # Return useful field errors without echoing request bodies or internal context.
    errors = [
        {"loc": list(error["loc"]), "msg": error["msg"], "type": error["type"]}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.exception_handler(RedisError)
async def redis_unavailable(request: Request, exc: RedisError):
    logger.warning('redis_unavailable')
    return JSONResponse(status_code=503, content={'detail': 'Redis unavailable'})


@app.get('/health')
def health():
    return {'status': 'ok'}


@app.get('/ready')
def ready():
    healthy = redis_healthy()
    return JSONResponse(status_code=200 if healthy else 503,
                        content={'status': 'ready' if healthy else 'not_ready'})


@app.post("/ask")
def ask(body: AskRequest, api_key: str = Depends(verify_api_key)):
    check_rate_limit(api_key)
    check_budget()
    answer = llm_ask(body.question)
    # The mock returns text without provider usage: estimate one token per four
    # UTF-8 bytes. A real provider integration should supply its actual usage.
    record_cost(math.ceil(len(body.question.encode('utf-8')) / 4),
                math.ceil(len(answer.encode('utf-8')) / 4))
    return {"question": body.question, "answer": answer}
