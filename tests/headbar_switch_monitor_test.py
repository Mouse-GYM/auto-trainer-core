import dataclasses
import math
from typing import List

import pytest

from autotrainer.core.analysis.animal_evasion_alarm import AnimalEvasionAlarm
from autotrainer.core.analysis.head_fix_measurement import HeadFixMeasurement
from autotrainer.core.analysis.headbar_switch_monitor import HeadbarSwitchMonitor, HeadbarSwitchMonitorContext
from autotrainer.core.analysis.sensor_analysis import SensorAnalysis
from autotrainer.core.testing import feed_headbar_switch


@pytest.fixture(autouse=True)
def _use_mock_event_manager(mock_event_manager):
    pass


@pytest.fixture
def monitor():
    return HeadbarSwitchMonitor()


@pytest.fixture
def notifications(monitor):
    received = []
    monitor.property_changed += lambda *args: received.append(args)
    return received


def test_closed_without_full_window_is_not_evaluated(monitor, notifications):
    feed_headbar_switch(monitor.update, True, 10, duration=0.9)

    assert not monitor.is_engaged
    assert monitor.context.last_engaged_perf_c == -math.inf
    assert notifications == []


def test_first_open_evaluation_records_opening_silently(monitor, notifications):
    feed_headbar_switch(monitor.update, False, 10)

    assert not monitor.is_engaged
    assert monitor.context.last_disengaged_perf_c == 10
    assert notifications == []


def test_first_closed_evaluation_engages(monitor, notifications):
    feed_headbar_switch(monitor.update, True, 10)

    assert monitor.is_engaged
    assert monitor.context.last_engaged_perf_c == 10
    assert notifications == [("is_engaged", True, False)]


def test_engages_on_closed_majority_of_last_second(monitor, notifications):
    fed: List[HeadFixMeasurement] = []

    def receive(measurements):
        fed.extend(measurements)
        monitor.update(measurements)

    feed_headbar_switch(receive, False, 0)
    for batch in range(12):
        feed_headbar_switch(receive, True, 1.2 + batch * 0.12, duration=0.12)
        newest = fed[-1].timestamp / 1e9
        window = [measurement.switch for measurement in fed
                  if measurement.timestamp / 1e9 > newest - HeadbarSwitchMonitor.WINDOW_DURATION]
        assert monitor.is_engaged is (2 * sum(window) > len(window)), f"after batch {batch}"

    assert monitor.is_engaged
    assert notifications == [("is_engaged", True, False)]
    assert monitor.context.last_engaged_perf_c == 1.2


@pytest.mark.parametrize("first_closed, expected_engaged", [(True, False), (False, True)])
def test_evaluates_share_of_closed_readings(monitor, notifications, first_closed, expected_engaged):
    feed_headbar_switch(monitor.update, first_closed, 0, duration=0.36)
    feed_headbar_switch(monitor.update, not first_closed, 0.36, duration=0.72)

    assert monitor.is_engaged is expected_engaged
    assert notifications == ([("is_engaged", True, False)] if expected_engaged else [])


def test_glitch_does_not_backdate_later_opening(monitor, notifications):
    feed_headbar_switch(monitor.update, True, 0)
    feed_headbar_switch(monitor.update, False, 1.2, duration=0.096)
    feed_headbar_switch(monitor.update, True, 1.3)
    assert monitor.is_engaged
    assert notifications == [("is_engaged", True, False)]

    feed_headbar_switch(monitor.update, False, 2.6)

    assert not monitor.is_engaged
    assert monitor.context.last_disengaged_perf_c == 2.6


def test_gap_restarts_full_window_wait(monitor, notifications):
    feed_headbar_switch(monitor.update, True, 0)
    feed_headbar_switch(monitor.update, False, 3, duration=0.9)
    assert monitor.is_engaged
    assert notifications == [("is_engaged", True, False)]

    feed_headbar_switch(monitor.update, False, 3.9, duration=0.3)

    assert not monitor.is_engaged
    assert monitor.context.last_disengaged_perf_c == 3


@pytest.mark.parametrize("context, perf_c, expected", [
    pytest.param(HeadbarSwitchMonitorContext(is_engaged=True, last_engaged_perf_c=1), 5, False, id="never-read-open"),
    pytest.param(HeadbarSwitchMonitorContext(is_engaged=False, last_engaged_perf_c=1, last_disengaged_perf_c=2), 5,
                 True, id="reading-open-now"),
    pytest.param(HeadbarSwitchMonitorContext(is_engaged=True, last_engaged_perf_c=6, last_disengaged_perf_c=2), 5,
                 True, id="closed-after"),
    pytest.param(HeadbarSwitchMonitorContext(is_engaged=True, last_engaged_perf_c=5, last_disengaged_perf_c=2), 5,
                 True, id="closed-at"),
    pytest.param(HeadbarSwitchMonitorContext(is_engaged=True, last_engaged_perf_c=4, last_disengaged_perf_c=2), 5,
                 False, id="closed-before"),
])
def test_was_disengaged_since(context, perf_c, expected):
    assert context.was_disengaged_since(perf_c) is expected


@pytest.fixture
def analysis(monkeypatch):
    monkeypatch.setattr(AnimalEvasionAlarm, "use_daemon", False)
    return SensorAnalysis()


def test_filtered_weights_still_reach_switch_monitor(analysis):
    too_heavy = analysis.load_cell_monitor.config.weight_max_filter + 1

    def receive(measurements):
        analysis.measurements_received([dataclasses.replace(m, weight=too_heavy) for m in measurements])

    feed_headbar_switch(receive, True, 0)

    assert analysis.headbar_switch_monitor.is_engaged


def test_switch_monitor_updated_before_load_cell_monitor(analysis, monkeypatch):
    calls = []
    monkeypatch.setattr(analysis.headbar_switch_monitor, "update", lambda *args: calls.append("switch"))
    monkeypatch.setattr(analysis.load_cell_monitor, "update", lambda *args: calls.append("load cell"))

    analysis.measurements_received([HeadFixMeasurement(timestamp=1, switch=True)])

    assert calls == ["switch", "load cell"]


def test_detector_follows_analysis_switch_monitor(analysis):
    detector = analysis.autoclamp_self_disengage_detector
    feed_headbar_switch(analysis.measurements_received, False, 0)
    detector.on_clamp_engaged(2)
    feed_headbar_switch(analysis.measurements_received, True, 3)
    feed_headbar_switch(analysis.measurements_received, False, 5)

    assert detector.self_disengage_count == 1
    assert not analysis.load_cell_monitor.is_engaged


def test_is_headbar_switch_engaged_follows_monitor(analysis):
    assert not analysis.is_headbar_switch_engaged

    feed_headbar_switch(analysis.measurements_received, True, 0)
    assert analysis.is_headbar_switch_engaged

    feed_headbar_switch(analysis.measurements_received, False, 2)
    assert not analysis.is_headbar_switch_engaged
