"""Bounded Gemini attempt policy; never bypass the citation verifier."""
from __future__ import annotations
import math

STAGE_CAP = {"decompose": 5.0, "generate": 20.0, "validate": 12.0}
# Preserve time for the required generation and verification stages.
RESERVE = {"decompose": 19.0, "generate": 8.0, "validate": 0.0}
MIN_ATTEMPT = 2.0


def stage_budget(stage: str, provider_timeout: float, remaining: float) -> float:
    timeout = float(provider_timeout)
    if not math.isfinite(timeout) or timeout <= 0:
        timeout = 30.0
    return max(0.0, min(timeout, STAGE_CAP[stage], remaining - RESERVE[stage]))


def available_time(stage: str, budget: float, elapsed: float, remaining: float) -> float:
    return max(0.0, min(budget - elapsed, remaining - RESERVE[stage]))


def attempt_timeout(stage: str, attempt: int, available: float) -> float:
    # A read timeout consumes elapsed time, not just an attempt counter. Split
    # each sufficiently large window to leave a useful retry plus backoff.
    # Do not split a small remaining window into two ineffective calls.
    if attempt == 0:
        minimum, first_cap, retry_reserve = {
            "decompose": (4.8, 2.5, 2.3),
            "generate": (14.0, 12.0, 5.0),
            "validate": (9.0, 8.0, 3.5),
        }[stage]
        if available >= minimum:
            return min(first_cap, available - retry_reserve)
    return available


def retry_delay(status: int, retry_after: str | None) -> float | None:
    if status not in (429, 502, 503, 504):
        return None
    if retry_after:
        try:
            wait = float(retry_after)
        except ValueError:
            return None  # do not ignore a server-specified retry date
        if not math.isfinite(wait) or not 0 <= wait <= 3.0:
            return None
        return wait
    return 2.0 if status == 429 else 0.35


def can_retry(attempt: int, available: float, delay: float) -> bool:
    return attempt == 0 and available >= delay + MIN_ATTEMPT
