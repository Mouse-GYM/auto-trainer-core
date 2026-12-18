import enum
import math
import sys
import threading
import traceback
from typing import Optional, Callable, Dict, List

from autotrainer.core import get_perf_now, get_verbose_logger
from autotrainer.core.analysis.detector import BaseDetector, GroupBaseDetector
from autotrainer.core.configuration.watchdog_config import WatchdogConfig, WatchdogItemDetectorConfig


logger = get_verbose_logger(__name__)


WatchdogEvaluatePerfCounterT = Callable[[], Optional[float]]


class WatchdogItems(str, enum.Enum):

    MAIN_UI_THREAD = "main_ui_thread"
    DEVICE_READER = "device_reader"
    DEVICE_WRITER = "device_writer"
    POSE_PROCESS = "pose_process"
    POSE_DATA_MONITOR_PROC = "pose_data_monitor_proc"


class WatchdogItemDetector(BaseDetector[WatchdogItemDetectorConfig]):

    config_cls = WatchdogItemDetectorConfig
    use_daemon = False
    default_timer_delay = None
    need_explicit_check = True

    def __init__(
        self,
        name: str,
        perf_c_getter: WatchdogEvaluatePerfCounterT,
        watchdog_mon: "WatchdogMonitor",
        *,
        config: Optional[WatchdogItemDetectorConfig] = None,
        monitored_thread: Optional[threading.Thread] = None
    ):
        super().__init__(name=name, config=config)
        self._perf_c_getter = perf_c_getter
        self._watchdog_mon = watchdog_mon
        self.monitored_thread = monitored_thread

    def _check_state(self) -> Optional[float]:
        watch_perf_c = self._perf_c_getter()
        if watch_perf_c is None or math.isnan(watch_perf_c):
            engaged = False
        else:
            p_now = get_perf_now()
            age = p_now - watch_perf_c
            timeout = self.effective_timeout_trigger_delay
            engaged = age > timeout
            if engaged and not self._is_engaged:
                self._logger.error(
                    "watchdog %s timed out: age=%.1fs ; p_now=%.1f timeout_trigger_delay=%.1f",
                    self._name, age, p_now, timeout)
            elif not engaged and self._is_engaged:
                self._logger.notice("watchdog %s recovered from timed out ; duration=%.1f",
                                    self._name, p_now - self._engaged_perf_c)
        self.is_engaged = engaged
        return None

    @property
    def effective_timeout_trigger_delay(self) -> float:
        """Seconds. The first that is set wins: the monitor's per-item override (items_override_trigger_delay), then
        this item's own config (override_timeout_trigger_delay), then the monitor's global timeout_trigger_delay.
        Read at every check, so a configuration assigned to the monitor later applies to items already registered."""
        mon_config = self._watchdog_mon.config
        timeout = mon_config.items_override_trigger_delay.get(self._name)
        if timeout is None:
            timeout = self._config.override_timeout_trigger_delay
        if timeout is None:
            timeout = mon_config.timeout_trigger_delay
        return timeout


class WatchdogMonitor(GroupBaseDetector[WatchdogConfig, WatchdogItemDetector]):

    config_cls = WatchdogConfig

    use_daemon = True
    default_timer_delay = 1  # "refresh" rate

    _sub_detectors: Dict[str, WatchdogItemDetector]

    def register_watchdog(
        self,
        name: str,
        getter: WatchdogEvaluatePerfCounterT,
        *,
        config: Optional[WatchdogItemDetectorConfig] = None,
        monitored_thread: Optional[threading.Thread] = None,
    ):
        watch = WatchdogItemDetector(name, getter, self, config=config, monitored_thread=monitored_thread)
        self.register_sub_detector(name, watch)

    def unregister_watchdog(self, name: str):
        self.unregister_sub_detector(name)

    @property
    def engaged_watchdogs(self) -> List[str]:
        return self.engaged_reasons

    @property
    def watchdog_items(self) -> List[WatchdogItemDetector]:
        with self._lock:
            return [ctx.detector for ctx in self._sub_detectors.values()]

    def _check_state(self, *, force: bool=False) -> Optional[float]:
        prev_engaged = set(det.name for det in self.watchdog_items if det.is_engaged)
        try:
            return super()._check_state(force=force)
        finally:
            new_engaged = [det for det in self.watchdog_items if det.is_engaged]
            for det in new_engaged:
                if det.name in prev_engaged or det.monitored_thread is None:
                    continue
                for th in threading.enumerate():
                    if th == det.monitored_thread:
                        frames = sys._current_frames()
                        frame = frames.get(th.ident)  # noqa
                        if frame is not None:
                            lines = traceback.format_stack(frame, limit=10)
                            logger.info("%s thread %s stack (%s / %s):\n%s",
                                         det.name, th.name, th.ident, th.native_id, "".join(lines))
