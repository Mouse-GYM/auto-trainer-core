import math
import threading
from typing import Optional

import pytest
import yaml

from autotrainer.core import get_perf_now, SystemConfigurationLoader
from autotrainer.core.analysis.watchdog_monitor import WatchdogMonitor
from autotrainer.core.configuration import SystemConfigurationDumper
from autotrainer.core.configuration.watchdog_config import WatchdogItemDetectorConfig, WatchdogConfig
from autotrainer.core.testing import increase_simulate_perf_now


@pytest.fixture
def watchdog_mon(mock_get_perf_now) -> WatchdogMonitor:  # noqa
    mon = WatchdogMonitor()
    try:
        yield mon  # noqa
    finally:
        mon.stop()


@pytest.mark.parametrize("start_perf_c", [None, "get_perf_now"])
@pytest.mark.parametrize("timeout_trigger", [5, 15])
def test_normal_watchdog_item(watchdog_mon, timeout_trigger, start_perf_c):
    if start_perf_c == "get_perf_now":
        start_perf_c = get_perf_now()
    start_perf_c: Optional[float]
    mon = watchdog_mon
    cfg = mon.config
    cfg.timeout_trigger_delay = timeout_trigger
    def mon_check():
        mon.check_state(force=True)
    assert len(mon.sub_detectors) == 0
    assert not mon.is_engaged
    w1_perf_c = start_perf_c
    def watch1():
        return w1_perf_c
    mon.register_watchdog(watch1.__name__, watch1)
    det = mon.get_sub_detector(watch1.__name__)
    assert det is not None
    assert len(mon.sub_detectors) == 1
    mon_check()
    assert not mon.is_engaged and not det.is_engaged
    w1_perf_c = get_perf_now()
    mon_check()
    assert not mon.is_engaged and not det.is_engaged
    increase_simulate_perf_now(cfg.timeout_trigger_delay / 2)
    mon_check()
    assert not mon.is_engaged and not det.is_engaged
    increase_simulate_perf_now(cfg.timeout_trigger_delay / 2)
    mon_check()
    assert mon.is_engaged and det.is_engaged
    w1_perf_c = get_perf_now()
    mon_check()
    assert not mon.is_engaged and not det.is_engaged
    # retrigger it :
    increase_simulate_perf_now(cfg.timeout_trigger_delay)
    mon_check()
    assert mon.is_engaged and det.is_engaged
    mon.unregister_watchdog(watch1.__name__)
    mon_check()
    assert not mon.is_engaged and det.is_engaged, \
        "after unregister and new mon check_state the watchdog mon is disengaged but the detector is still engaged"


def test_with_2_watchdogs(watchdog_mon):
    mon = watchdog_mon
    cfg = mon.config
    def mon_check():
        mon.check_state(force=True)
    assert len(mon.sub_detectors) == 0
    assert not mon.is_engaged
    w1_perf_c = get_perf_now()
    def watch1():
        return w1_perf_c
    w2_perf_c = get_perf_now()
    def watch2():
        return w2_perf_c
    assert len(mon.sub_detectors) == 0
    mon.register_watchdog(watch1.__name__, watch1)
    assert len(mon.sub_detectors) == 1
    mon.register_watchdog(watch2.__name__, watch2)
    assert len(mon.sub_detectors) == 2
    mon_check()
    assert not mon.is_engaged
    increase_simulate_perf_now(cfg.timeout_trigger_delay / 2)
    mon_check()
    assert not mon.is_engaged
    increase_simulate_perf_now(1 + cfg.timeout_trigger_delay / 2)
    mon_check()
    assert mon.is_engaged
    assert mon.engaged_watchdogs == mon.engaged_reasons == [watch1.__name__, watch2.__name__]
    #
    det1 = mon.get_sub_detector(watch1.__name__)
    assert det1 is not None
    det1.config.use = False
    mon_check()
    assert mon.is_engaged
    assert mon.engaged_watchdogs == mon.engaged_reasons == [watch2.__name__]
    det1.config.use = True
    #
    w1_perf_c = get_perf_now()
    mon_check()
    assert mon.is_engaged
    assert mon.engaged_watchdogs == mon.engaged_reasons == [watch2.__name__]
    w2_perf_c = get_perf_now()
    mon_check()
    assert not mon.is_engaged


def test_without_allow_resume(watchdog_mon):
    mon = watchdog_mon
    cfg = mon.config
    def mon_check():
        mon.check_state(force=True)
    assert len(mon.sub_detectors) == 0
    assert not mon.is_engaged
    w1_perf_c = get_perf_now()
    def watch1():
        return w1_perf_c
    mon.register_watchdog(watch1.__name__, watch1)
    det = mon.get_sub_detector(watch1.__name__)
    assert det is not None
    mon_check()
    assert not det.is_engaged and not mon.is_engaged
    det.config.allow_autoresume_on_cleared = False
    increase_simulate_perf_now(cfg.timeout_trigger_delay)
    mon_check()
    assert det.is_engaged and mon.is_engaged
    w1_perf_c = get_perf_now()
    mon_check()
    assert not det.is_engaged and mon.is_engaged, "watchdog monitor keeps engaged despite watchdog item recovered"
    assert mon.engaged_watchdogs == [watch1.__name__]
    #
    det.config.allow_autoresume_on_cleared = True
    mon_check()
    assert not det.is_engaged and not mon.is_engaged and mon.engaged_watchdogs == []


@pytest.mark.parametrize("provided", [None, 15, 60])
def test_watch_item_custom_config(watchdog_mon, provided):
    mon = watchdog_mon
    def watch1():
        return 0

    cfg = None if provided is None else WatchdogItemDetectorConfig(override_timeout_trigger_delay=provided)
    mon.register_watchdog(watch1.__name__, watch1, config=cfg)
    det = mon.get_sub_detector(watch1.__name__)
    assert det is not None
    assert det.config.override_timeout_trigger_delay == provided


@pytest.mark.parametrize("override_delay", [5, 60])
def test_item_custom_config_with_monitor(watchdog_mon, override_delay):
    mon = watchdog_mon
    def watch1():
        return 0

    mon.config.items_override_trigger_delay[watch1.__name__] = override_delay
    mon.register_watchdog(watch1.__name__, watch1)
    det = mon.get_sub_detector(watch1.__name__)
    assert det is not None
    assert det.effective_timeout_trigger_delay == override_delay


def test_log_stack_on_engaged(watchdog_mon, caplog):
    mon = watchdog_mon
    def watch1():
        return -math.inf

    engaged = threading.Event()
    def on_prop_changed(name, value, old):
        if name == mon.IS_ENGAGED and value:
            engaged.set()

    mon.property_changed += on_prop_changed
    cur_thread = threading.current_thread()
    mon.register_watchdog(watch1.__name__, watch1, monitored_thread=cur_thread)
    mon.check_state(force=True)
    assert engaged.wait(3)  # should be fast
    assert f"watch1 thread {cur_thread.name} stack" in caplog.text



@pytest.mark.parametrize("bad", [-math.inf, -1, 0, math.inf, math.nan])
def test_invalid_config_timeout_trigger(bad):
    with pytest.raises(ValueError, match="invalid timeout_trigger_delay:"):
        WatchdogConfig(timeout_trigger_delay=bad)


@pytest.mark.parametrize("bad", [-math.inf, -1, 0, math.inf, math.nan])
def test_invalid_config_override_timeout_trigger(bad):
    with pytest.raises(ValueError, match="invalid watchdog trigger delay for"):
        WatchdogConfig(items_override_trigger_delay=dict(foo=bad))


def test_dump_config_keeps_item_override():
    cfg = WatchdogConfig()
    cfg.items_override_trigger_delay["foo_bar"] = 30
    cfg.items_override_trigger_delay["fooBarBaz"] = 50
    txt = yaml.dump(cfg, Dumper=SystemConfigurationDumper)
    after = yaml.load(txt, Loader=SystemConfigurationLoader)
    assert isinstance(after, WatchdogConfig)
    assert after == cfg
    xp = dict(foo_bar=30, fooBarBaz=50)
    assert after.items_override_trigger_delay == xp  # particularly


def test_watchdog_item_effective_timeout(watchdog_mon):
    mon = watchdog_mon
    mon_cfg = mon.config
    def w1():
        return 0
    mon.register_watchdog("w1", w1)
    det = mon.get_sub_detector("w1")
    assert det is not None
    #
    assert det.effective_timeout_trigger_delay == mon_cfg.timeout_trigger_delay
    #
    mon_cfg.items_override_trigger_delay["w1"] = 88
    assert det.effective_timeout_trigger_delay == 88
    #
    det.config.override_timeout_trigger_delay = 3
    assert det.effective_timeout_trigger_delay == 88, \
        "the monitor items_override dict overrides the possible detector config override value"
    #
    del mon_cfg.items_override_trigger_delay["w1"]
    assert det.effective_timeout_trigger_delay == 3
