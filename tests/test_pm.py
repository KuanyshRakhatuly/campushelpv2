"""Метрики потока, DORA, Монте-Карло, WSJF и проверка чисел статус-бота — на синтетических данных."""

import datetime as dt

import pytest

from pm import metrics
from pm.status_bot import unverified_numbers
from pm.wsjf import rank

UTC = dt.UTC


def t(day, hour=10):
    return dt.datetime(2026, 12, day, hour, tzinfo=UTC).isoformat().replace("+00:00", "Z")


def label_event(num, day, name, kind="labeled", hour=10):
    return {"issue": {"number": num}, "event": kind, "label": {"name": name}, "created_at": t(day, hour)}


@pytest.fixture
def snapshot():
    issues = [
        # #1: в работе 1-го, на ревью 2-го, закрыт 3-го → cycle 2 дня
        {"number": 1, "title": "A", "state": "closed", "state_reason": "completed", "created_at": t(1, 8), "closed_at": t(3), "labels": []},
        # #2: в работе с 2-го, закрыт 6-го → cycle 4 дня
        {"number": 2, "title": "B", "state": "closed", "state_reason": "completed", "created_at": t(1, 8), "closed_at": t(6), "labels": []},
        # #3: в работе с 4-го, открыт и заблокирован
        {"number": 3, "title": "C", "state": "open", "created_at": t(1, 8), "closed_at": None, "labels": [{"name": "blocked"}]},
        # #4: отменён — не учитывается
        {"number": 4, "title": "D", "state": "closed", "state_reason": "not_planned", "created_at": t(1), "closed_at": t(2), "labels": []},
        # #5: инцидент после деплоя 5-го, закрыт через 3 часа
        {
            "number": 5,
            "title": "Сайт 500",
            "state": "closed",
            "created_at": t(5, 12),
            "closed_at": t(5, 15),
            "labels": [{"name": "incident"}],
        },
    ]
    events = [
        label_event(1, 1, metrics.IN_PROGRESS),
        label_event(1, 2, metrics.REVIEW),
        {"issue": {"number": 1}, "event": "closed", "created_at": t(3)},
        label_event(2, 2, metrics.IN_PROGRESS),
        {"issue": {"number": 2}, "event": "closed", "created_at": t(6)},
        label_event(3, 4, metrics.IN_PROGRESS),
    ]
    deployments = [
        {"created_at": t(2, 12), "sha": "a", "statuses": [{"state": "success"}, {"state": "in_progress"}]},
        {"created_at": t(4, 12), "sha": "b", "statuses": [{"state": "failure"}]},
        {"created_at": t(5, 10), "sha": "c", "statuses": [{"state": "success"}]},
    ]
    commits = [{"commit": {"committer": {"date": t(2, 8)}}}, {"commit": {"committer": {"date": t(4, 8)}}}]
    return {"issues": issues, "issue_events": events, "deployments": deployments, "commits": commits}


def test_flow_summary(snapshot):
    items = metrics.build_items(snapshot)
    assert {i.number for i in items} == {1, 2, 3, 5}
    s = metrics.flow_summary(items, dt.datetime(2026, 12, 1, tzinfo=UTC), dt.datetime(2026, 12, 8, tzinfo=UTC))
    assert s["throughput"] == 3  # 1, 2 и инцидент 5
    assert s["wip_at_end"] == 1 and s["blocked_now"] == 1
    item1 = next(i for i in items if i.number == 1)
    assert item1.cycle_days == pytest.approx(2.0)
    assert item1.state_at(dt.datetime(2026, 12, 2, 12, tzinfo=UTC)) == "Review"


def test_cfd_and_bottleneck(snapshot):
    items = metrics.build_items(snapshot)
    rows = metrics.cfd(items, dt.date(2026, 12, 1), dt.date(2026, 12, 6))
    last = rows[-1]
    assert last["Done"] == 3 and last["In Progress"] == 1
    tis = metrics.time_in_state(items, dt.datetime(2026, 12, 8, tzinfo=UTC))
    assert tis["In Progress"] > tis["Review"]


def test_dora(snapshot):
    r = metrics.dora(snapshot, dt.datetime(2026, 12, 1, tzinfo=UTC), dt.datetime(2026, 12, 8, tzinfo=UTC))
    assert r["deploys_total"] == 3 and r["deploys_ok"] == 2
    # провальный деплой + инцидент через 2 ч после успешного деплоя 5-го → 2 из 3
    assert r["change_failure_rate"] == pytest.approx(0.667, abs=0.001)
    assert r["lead_time_hours_median"] == pytest.approx((4 + 26) / 2)  # 4 ч и 26 ч
    assert r["levels"]["change_failure_rate"] == "Low"


def test_monte_carlo_is_reproducible_and_ordered():
    np = pytest.importorskip("numpy")
    from pm.monte_carlo import forecast

    history = np.array([0, 3, 5, 8, 2, 4])
    a = forecast(history, 20, dt.date(2026, 12, 14), runs=2000, seed=1)
    b = forecast(history, 20, dt.date(2026, 12, 14), runs=2000, seed=1)
    assert (a.weeks == b.weeks).all()
    assert a.percentile_weeks(50) <= a.percentile_weeks(85) <= a.percentile_weeks(95)


def test_wsjf_rank():
    rows = [
        {"id": "A", "business_value": "8", "time_criticality": "5", "risk_reduction": "3", "job_size": "8"},
        {"id": "B", "business_value": "5", "time_criticality": "8", "risk_reduction": "8", "job_size": "3"},
    ]
    ranked = rank(rows)
    assert [r["id"] for r in ranked] == ["B", "A"]
    assert ranked[0]["wsjf"] == pytest.approx(7.0)


def test_status_bot_flags_invented_numbers():
    facts = {"closed": 7, "ci_success_rate": 0.92, "period": "01.12.2026–07.12.2026"}
    text = "За неделю закрыто 7 задач, CI успешен в 92 % запусков, скорость выросла на 15 %."
    assert unverified_numbers(text, facts) == ["15"]


def test_dashboard_renders_without_errors():
    pytest.importorskip("streamlit")
    pytest.importorskip("pandas")
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file("../pm/dashboard.py", default_timeout=60)
    at.run()
    assert not at.exception
