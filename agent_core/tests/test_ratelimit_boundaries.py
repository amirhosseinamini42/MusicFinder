from concurrent.futures import ThreadPoolExecutor

import pytest

from agent_core.core.ratelimit import SlidingWindowLimiter


class FakeClock:
    def __init__(self, initial=100.0):
        self.current = initial

    def __call__(self):
        return self.current

    def advance(self, seconds):
        self.current += seconds


def test_limit_rejects_requests_after_quota_is_exhausted():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(
        limit=3,
        window_seconds=60,
        clock=clock,
    )

    assert limiter.allow("user-a") is True
    assert limiter.allow("user-a") is True
    assert limiter.allow("user-a") is True
    assert limiter.allow("user-a") is False


def test_expired_requests_release_capacity_at_exact_boundary():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(
        limit=1,
        window_seconds=10,
        clock=clock,
    )

    assert limiter.allow("user-a") is True
    assert limiter.allow("user-a") is False

    clock.advance(9.999)
    assert limiter.allow("user-a") is False

    clock.advance(0.001)
    assert limiter.allow("user-a") is True


def test_users_have_independent_rate_limits():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(
        limit=1,
        window_seconds=60,
        clock=clock,
    )

    assert limiter.allow("user-a") is True
    assert limiter.allow("user-b") is True

    assert limiter.allow("user-a") is False
    assert limiter.allow("user-b") is False



def test_max_keys_never_clears_existing_users_rate_limits():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(
        limit=1,
        window_seconds=60,
        clock=clock,
        max_keys=1,
    )

    assert limiter.allow("user-a") is True

    # A new key must not erase or bypass the existing user's quota.
    assert limiter.allow("user-b") is False

    # user-a has already used its quota and must remain blocked.
    assert limiter.allow("user-a") is False


def test_concurrent_requests_cannot_exceed_the_limit():
    clock = FakeClock()
    limit = 10

    limiter = SlidingWindowLimiter(
        limit=limit,
        window_seconds=60,
        clock=clock,
    )

    request_count = 100

    with ThreadPoolExecutor(max_workers=20) as executor:
        results = list(
            executor.map(
                limiter.allow,
                ["same-user"] * request_count,
            )
        )

    assert sum(results) == limit

def test_expired_keys_release_capacity_without_resetting_active_users():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(
        limit=1,
        window_seconds=10,
        clock=clock,
        max_keys=1,
    )

    assert limiter.allow("user-a") is True
    assert limiter.allow("user-b") is False
    assert limiter.allow("user-a") is False

    clock.advance(10)

    # The expired key is reclaimed, so a new user can enter.
    assert limiter.allow("user-b") is True
    assert limiter.allow("user-b") is False