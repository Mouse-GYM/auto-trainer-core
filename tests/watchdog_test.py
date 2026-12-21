import io
import math
import threading
from typing import Optional

import pytest
import yaml

from autotrainer.core import get_perf_now, SystemConfiguration, SystemConfigurationLoader
from autotrainer.core.analysis.watchdog_monitor import WatchdogItems, WatchdogMonitor
from autotrainer.core.configuration import GenericSafeLoader, SystemConfigurationDumper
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



@pytest.mark.parametrize("bad", [-math.inf, -1, 0, math.inf, math.nan, "5", None, True])
def test_invalid_config_timeout_trigger(bad):
    with pytest.raises(ValueError, match="invalid timeout_trigger_delay:"):
        WatchdogConfig(timeout_trigger_delay=bad)


@pytest.mark.parametrize("bad", [-math.inf, -1, 0, math.inf, math.nan, "30", None, True])
def test_invalid_config_override_timeout_trigger(bad):
    with pytest.raises(ValueError, match="invalid watchdog trigger delay for"):
        WatchdogConfig(items_override_trigger_delay=dict(foo=bad))


def test_dump_config_writes_item_override_keys_in_camel_case():
    cfg = WatchdogConfig()
    cfg.items_override_trigger_delay["foo_bar"] = 30
    cfg.items_override_trigger_delay["fooBarBaz"] = 50
    txt = yaml.dump(cfg, Dumper=SystemConfigurationDumper)
    assert yaml.load(txt, Loader=GenericSafeLoader)["itemsOverrideTriggerDelay"] == dict(fooBar=30, fooBarBaz=50)
    after = yaml.load(txt, Loader=SystemConfigurationLoader)
    assert isinstance(after, WatchdogConfig)
    assert after.items_override_trigger_delay == dict(foo_bar=30, foo_bar_baz=50)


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


def test_override_assigned_after_registration_controls_engagement(watchdog_mon):
    watchdog_mon.register_watchdog("item", lambda: get_perf_now() - 30)
    watchdog_mon.check_state(force=True)
    assert watchdog_mon.is_engaged

    watchdog_mon.config = WatchdogConfig(items_override_trigger_delay={"item": 60})
    watchdog_mon.check_state(force=True)
    assert not watchdog_mon.is_engaged

    watchdog_mon.config = WatchdogConfig()
    watchdog_mon.check_state(force=True)
    assert watchdog_mon.is_engaged


def test_monitor_override_wins_over_item_config_for_engagement(watchdog_mon):
    item_cfg = WatchdogItemDetectorConfig(override_timeout_trigger_delay=60)
    watchdog_mon.register_watchdog("item", lambda: get_perf_now() - 30, config=item_cfg)
    watchdog_mon.check_state(force=True)
    assert not watchdog_mon.is_engaged

    watchdog_mon.config = WatchdogConfig(items_override_trigger_delay={"item": 10})
    watchdog_mon.check_state(force=True)
    assert watchdog_mon.is_engaged


def test_items_override_none_is_empty_mapping():
    assert WatchdogConfig(items_override_trigger_delay=None).items_override_trigger_delay == {}


def test_items_override_not_a_mapping_is_rejected():
    with pytest.raises(ValueError, match="invalid items_override_trigger_delay"):
        WatchdogConfig(items_override_trigger_delay=["a"])


@pytest.mark.parametrize("bad", [-math.inf, -1, 0, math.inf, math.nan, "30", True])
def test_invalid_item_config_override_timeout_trigger(bad):
    with pytest.raises(ValueError, match="invalid override_timeout_trigger_delay:"):
        WatchdogItemDetectorConfig(override_timeout_trigger_delay=bad)


def _system_config_text(version_offset, watchdog_lines):
    return (f"!SystemConfiguration\nversion: {SystemConfiguration.version + version_offset}\n"
            "watchdog: !WatchDogConfig\n" + "".join(f"  {line}\n" for line in watchdog_lines))


@pytest.mark.parametrize("version_offset", [0, 1])
@pytest.mark.parametrize("watchdog_line, setting", [
    ('timeoutTriggerDelay: "5"', "timeout_trigger_delay"),
    ("timeoutTriggerDelay:", "timeout_trigger_delay"),
    ("timeoutTriggerDelay: .inf", "timeout_trigger_delay"),
    ("itemsOverrideTriggerDelay: [a]", "items_override_trigger_delay"),
])
def test_invalid_watchdog_value_in_file_names_the_setting(version_offset, watchdog_line, setting):
    text = _system_config_text(version_offset, [watchdog_line])
    with pytest.raises(ValueError, match=f"invalid {setting}"):
        SystemConfiguration.load_yaml(io.StringIO(text))


@pytest.mark.parametrize("version_offset", [0, 1])
def test_empty_items_override_in_file_loads_as_no_overrides(version_offset):
    text = _system_config_text(version_offset, ["itemsOverrideTriggerDelay:"])
    assert SystemConfiguration.load_yaml(io.StringIO(text)).watchdog.items_override_trigger_delay == {}


@pytest.mark.parametrize("name, in_file", [
    (WatchdogItems.MAIN_UI_THREAD, "mainUiThread"),
    ("main_ui_thread", "mainUiThread"),
    ("pose_data_monitor_proc", "poseDataMonitorProc"),
    ("camera.left", "camera.left"),
    ("cam1", "cam1"),
])
def test_override_key_is_camel_case_in_file(name, in_file):
    cfg = SystemConfiguration()
    cfg.watchdog.items_override_trigger_delay[name] = 30
    text = cfg.dump_yaml()
    assert yaml.load(text, Loader=GenericSafeLoader)["watchdog"]["itemsOverrideTriggerDelay"] == {in_file: 30}
    reloaded = SystemConfiguration.load_yaml(io.StringIO(text))
    assert reloaded.watchdog.items_override_trigger_delay == {name: 30}


def test_every_watchdog_item_override_survives_save_and_reload():
    cfg = SystemConfiguration()
    for item in WatchdogItems:
        cfg.watchdog.items_override_trigger_delay[item] = 30
    reloaded = SystemConfiguration.load_yaml(io.StringIO(cfg.dump_yaml()))
    assert reloaded.watchdog.items_override_trigger_delay == {item.value: 30 for item in WatchdogItems}


@pytest.mark.parametrize("version_offset", [-1, 0, 1])
def test_camel_case_override_key_in_file_applies_to_item(watchdog_mon, version_offset):
    text = _system_config_text(version_offset, ["itemsOverrideTriggerDelay:", "  mainUiThread: 60"])
    cfg = SystemConfiguration.load_yaml(io.StringIO(text))
    assert cfg.watchdog.items_override_trigger_delay == {"main_ui_thread": 60}
    watchdog_mon.config = cfg.watchdog
    watchdog_mon.register_watchdog(WatchdogItems.MAIN_UI_THREAD, lambda: get_perf_now() - 30)
    watchdog_mon.check_state(force=True)
    assert not watchdog_mon.is_engaged


def test_snake_case_override_key_in_file_loads_and_is_saved_in_camel_case():
    text = _system_config_text(0, ["itemsOverrideTriggerDelay:", "  main_ui_thread: 30"])
    cfg = SystemConfiguration.load_yaml(io.StringIO(text))
    assert cfg.watchdog.items_override_trigger_delay == {"main_ui_thread": 30}
    saved = yaml.load(cfg.dump_yaml(), Loader=GenericSafeLoader)
    assert saved["watchdog"]["itemsOverrideTriggerDelay"] == {"mainUiThread": 30}


@pytest.mark.parametrize("attr, value, match", [
    ("timeout_trigger_delay", math.nan, "invalid timeout_trigger_delay"),
    ("items_override_trigger_delay", {"main_ui_thread": "30"}, "invalid watchdog trigger delay for 'main_ui_thread'"),
    ("items_override_trigger_delay", ["a"], "invalid items_override_trigger_delay"),
])
def test_save_fails_on_threshold_set_invalid_after_construction(tmp_path, attr, value, match):
    cfg = SystemConfiguration()
    cfg.save_default(tmp_path)
    path = SystemConfiguration.make_default_yaml_config_path(tmp_path)
    saved = path.read_bytes()
    setattr(cfg.watchdog, attr, value)
    with pytest.raises(ValueError, match=match):
        cfg.save_default(tmp_path)
    assert path.read_bytes() == saved
