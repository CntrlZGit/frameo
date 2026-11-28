
# ============================================================
# FRAMEO — Intelligent Movie Discovery Platform
# Developed by CntrlZ
# ============================================================

"""Tests for persistent provider quotas and concurrent reservations."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from frameo.integrations.quota import (
    ProviderQuotaManager,
    ProviderQuotaPolicy,
    ProviderQuotaExceededError,
)


# ============================================================
# 01. SHARED QUOTA FIXTURE
# ============================================================

@pytest.fixture
def quota_environment(tmp_path):
    """Provide an isolated quota database and controllable clock."""

    current_time = [1_800_000_000.0]

    policies = {
        "gemini": ProviderQuotaPolicy(
            requests_per_minute=3,
            requests_per_day=5,
        ),
        "tmdb": ProviderQuotaPolicy(
            requests_per_minute=5,
            requests_per_day=10,
        ),
    }

    database_path = tmp_path / "provider_quota.db"

    manager = ProviderQuotaManager(
        database_path=database_path,
        policies=policies,
        clock=lambda: current_time[0],
    )

    return manager, current_time, database_path, policies


# ============================================================
# 02. QUOTA POLICY VALIDATION
# ============================================================

@pytest.mark.parametrize(
    ("minute_limit", "daily_limit"),
    [
        (0, 10),
        (5, 0),
        (10, 5),
    ],
)
def test_invalid_quota_policy(minute_limit, daily_limit):
    with pytest.raises(ValueError):
        ProviderQuotaPolicy(
            requests_per_minute=minute_limit,
            requests_per_day=daily_limit,
        )


# ============================================================
# 03. REQUEST RESERVATION
# ============================================================

def test_initial_provider_quota(quota_environment):
    manager, _, _, _ = quota_environment

    stats = manager.get_stats("gemini")

    assert stats["minute_used"] == 0
    assert stats["day_used"] == 0
    assert stats["minute_remaining"] == 3
    assert stats["day_remaining"] == 5


def test_successful_reservation(quota_environment):
    manager, _, _, _ = quota_environment

    decision = manager.reserve("gemini")

    assert decision.allowed is True
    assert decision.provider == "gemini"
    assert decision.remaining_minute == 2
    assert decision.remaining_day == 4

    stats = manager.get_stats("gemini")

    assert stats["minute_used"] == 1
    assert stats["day_used"] == 1


def test_provider_quotas_are_independent(quota_environment):
    manager, _, _, _ = quota_environment

    manager.reserve("gemini")
    manager.reserve("gemini")
    manager.reserve("tmdb")

    assert manager.get_stats("gemini")["day_used"] == 2
    assert manager.get_stats("tmdb")["day_used"] == 1


# ============================================================
# 04. MINUTE AND DAILY QUOTA PROTECTION
# ============================================================

def test_minute_quota_exhaustion(quota_environment):
    manager, _, _, _ = quota_environment

    for _ in range(3):
        assert manager.reserve("gemini").allowed

    decision = manager.reserve("gemini")

    assert decision.allowed is False
    assert decision.remaining_minute == 0
    assert decision.retry_after > 0

    assert manager.get_stats("gemini")["day_used"] == 3


def test_minute_quota_recovery(quota_environment):
    manager, current_time, _, _ = quota_environment

    for _ in range(3):
        assert manager.reserve("gemini").allowed

    assert not manager.reserve("gemini").allowed

    current_time[0] += 61

    decision = manager.reserve("gemini")

    assert decision.allowed
    assert decision.remaining_minute == 2
    assert decision.remaining_day == 1


def test_daily_quota_exhaustion_and_recovery(
    quota_environment,
):
    manager, current_time, _, _ = quota_environment

    for _ in range(3):
        assert manager.reserve("gemini").allowed

    current_time[0] += 61

    for _ in range(2):
        assert manager.reserve("gemini").allowed

    decision = manager.reserve("gemini")

    assert decision.allowed is False
    assert decision.remaining_day == 0
    assert decision.retry_after > 0

    current_time[0] += 86401

    decision = manager.reserve("gemini")

    assert decision.allowed
    assert decision.remaining_day == 4


def test_required_request_raises_when_exhausted(
    quota_environment,
):
    manager, _, _, _ = quota_environment

    for _ in range(3):
        manager.require_request("gemini")

    with pytest.raises(ProviderQuotaExceededError) as error:
        manager.require_request("gemini")

    assert error.value.provider == "gemini"
    assert error.value.retry_after > 0


# ============================================================
# 05. PERSISTENT QUOTA STORAGE
# ============================================================

def test_quota_survives_manager_recreation(
    quota_environment,
):
    manager, current_time, database_path, policies = (
        quota_environment
    )

    for _ in range(3):
        assert manager.reserve("gemini").allowed

    recreated_manager = ProviderQuotaManager(
        database_path=database_path,
        policies=policies,
        clock=lambda: current_time[0],
    )

    stats = recreated_manager.get_stats("gemini")

    assert stats["minute_used"] == 3
    assert stats["day_used"] == 3

    assert not recreated_manager.reserve("gemini").allowed


def test_denied_requests_do_not_consume_quota(
    quota_environment,
):
    manager, _, _, _ = quota_environment

    for _ in range(3):
        assert manager.reserve("gemini").allowed

    for _ in range(5):
        assert not manager.reserve("gemini").allowed

    stats = manager.get_stats("gemini")

    assert stats["minute_used"] == 3
    assert stats["day_used"] == 3


# ============================================================
# 06. CONCURRENT QUOTA RESERVATIONS
# ============================================================

def test_concurrent_reservations_respect_quota(
    quota_environment,
):
    manager, _, _, _ = quota_environment

    def reserve_request(_):
        return manager.reserve("gemini").allowed

    with ThreadPoolExecutor(max_workers=8) as executor:
        decisions = list(
            executor.map(reserve_request, range(20))
        )

    assert decisions.count(True) == 3
    assert decisions.count(False) == 17

    stats = manager.get_stats("gemini")

    assert stats["minute_used"] == 3
    assert stats["day_used"] == 3


def test_independent_managers_share_persistent_quota(
    quota_environment,
):
    manager, current_time, database_path, policies = (
        quota_environment
    )

    managers = [
        manager,
        ProviderQuotaManager(
            database_path=database_path,
            policies=policies,
            clock=lambda: current_time[0],
        ),
    ]

    def reserve_request(index):
        selected_manager = managers[index % len(managers)]

        return selected_manager.reserve("tmdb").allowed

    with ThreadPoolExecutor(max_workers=8) as executor:
        decisions = list(
            executor.map(reserve_request, range(20))
        )

    assert decisions.count(True) == 5
    assert decisions.count(False) == 15

    for selected_manager in managers:
        stats = selected_manager.get_stats("tmdb")

        assert stats["minute_used"] == 5
        assert stats["day_used"] == 5
