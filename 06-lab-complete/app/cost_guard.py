"""Redis token-cost ledger with UTC calendar-month or explicit day budgets."""
import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_CEILING
from fastapi import HTTPException
from app.redis_client import r

PRICE_INPUT_PER_1K = 0.00015
PRICE_OUTPUT_PER_1K = 0.0006
_UNITS_PER_USD = 1_000_000_000
_RECORD_SCRIPT = """
local total = redis.call('INCRBY', KEYS[1], ARGV[1])
redis.call('EXPIREAT', KEYS[1], ARGV[2])
return total
"""


def _budget_period() -> tuple[str, int, int]:
    # Redis clock keeps every worker on the same period; all usage lives in Redis.
    now = datetime.fromtimestamp(int(r.time()[0]), timezone.utc)
    daily = 'DAILY_BUDGET_USD' in os.environ and 'MONTHLY_BUDGET_USD' not in os.environ
    if daily:
        period = now.strftime('%Y-%m-%d')
        end = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        budget = os.environ['DAILY_BUDGET_USD']
    else:
        period = now.strftime('%Y-%m')
        end = now.replace(year=now.year + (now.month == 12), month=now.month % 12 + 1,
                          day=1, hour=0, minute=0, second=0, microsecond=0)
        budget = os.getenv('MONTHLY_BUDGET_USD', '10')
    return 'cost:' + period, int(Decimal(budget) * _UNITS_PER_USD), int(end.timestamp())


def check_budget() -> None:
    """Reject exhausted budgets before invoking the LLM."""
    key, budget, _ = _budget_period()
    if int(r.get(key) or 0) >= budget:
        raise HTTPException(status_code=402, detail='LLM budget exhausted')


def record_cost(input_tokens: int, output_tokens: int) -> float:
    """Atomically accumulate token cost as integer nano-dollars in Redis."""
    if input_tokens < 0 or output_tokens < 0:
        raise ValueError('Token counts must be nonnegative')
    cost = (Decimal(input_tokens) * Decimal(str(PRICE_INPUT_PER_1K))
            + Decimal(output_tokens) * Decimal(str(PRICE_OUTPUT_PER_1K))) / 1000
    units = int((cost * _UNITS_PER_USD).to_integral_value(rounding=ROUND_CEILING))
    key, _, expires = _budget_period()
    r.eval(_RECORD_SCRIPT, 1, key, units, expires)
    return units / _UNITS_PER_USD
