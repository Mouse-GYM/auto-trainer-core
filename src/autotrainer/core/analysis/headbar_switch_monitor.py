import dataclasses
import math
from collections import deque
from dataclasses import dataclass
from typing import Deque, Dict, Optional, Sequence, Tuple

from autotrainer.core.configuration.detector import DetectorConfig

from .detector import BaseDetector
from .head_fix_measurement import HeadFixMeasurement


@dataclass
class HeadbarSwitchMonitorContext:
    # replaced as a whole, like LoadCellMonitorContext, so readers get consistent fields without the lock
    is_engaged: bool = False
    last_engaged_perf_c: float = -math.inf
    last_disengaged_perf_c: float = -math.inf  # -inf until the switch has read open: tells a stuck switch apart

    def was_disengaged_since(self, perf_c: float) -> bool:
        if self.last_disengaged_perf_c == -math.inf:
            return False
        return not self.is_engaged or self.last_engaged_perf_c >= perf_c


class HeadbarSwitchMonitor(BaseDetector[DetectorConfig]):
    """Engaged while most load cell readings of the last WINDOW_DURATION carry a closed headbar switch.

    Change times are perf seconds: the start of the latest run of readings with the new value.
    """

    STATUS_PERIOD = 0.1  # seconds: the magnet board reports the switch with its general status, at 10 Hz
    # each load cell reading repeats the latest value: 10 status periods hold about 10 fresh ones
    WINDOW_DURATION = 10 * STATUS_PERIOD

    def __init__(self):
        super().__init__()
        self._context = HeadbarSwitchMonitorContext()
        self._readings: Deque[Tuple[float, bool]] = deque()  # (perf_c, closed)
        self._window_started_perf_c = math.inf
        self._last_closed: Optional[bool] = None
        self._run_started_perf_c: Dict[bool, float] = {True: -math.inf, False: -math.inf}

    def _check_state(self) -> Optional[float]:
        return None

    @property
    def context(self) -> HeadbarSwitchMonitorContext:
        return self._context

    @property
    def is_engaged(self) -> bool:
        return self._context.is_engaged

    def update(self, measurements: Sequence[HeadFixMeasurement]) -> None:
        if not measurements:
            return
        readings = self._readings
        for measurement in measurements:
            perf_c = measurement.timestamp / 1e9
            closed = bool(measurement.switch)
            if not readings or perf_c - readings[-1][0] > self.WINDOW_DURATION:
                # a few readings after a gap must not decide on their own
                readings.clear()
                self._window_started_perf_c = perf_c
            if closed != self._last_closed:
                self._run_started_perf_c[closed] = perf_c
                self._last_closed = closed
            readings.append((perf_c, closed))

        newest = readings[-1][0]
        while readings[0][0] <= newest - self.WINDOW_DURATION:
            readings.popleft()
        if newest - self._window_started_perf_c < self.WINDOW_DURATION:
            return
        closed_count = sum(1 for _, closed in readings if closed)
        self._set_engaged(2 * closed_count > len(readings))

    def _set_engaged(self, engaged: bool):
        with self._lock:
            changed = engaged != self._context.is_engaged
            # The first open evaluation records last_disengaged_perf_c without a notification, because is_engaged
            # did not change: that time is what shows the switch can read open.
            first_open = not engaged and self._context.last_disengaged_perf_c == -math.inf
            if not changed and not first_open:
                return
            run_started_perf_c = self._run_started_perf_c[engaged]
            if engaged:
                new_context = dataclasses.replace(
                    self._context, is_engaged=True, last_engaged_perf_c=run_started_perf_c)
            else:
                new_context = dataclasses.replace(
                    self._context, is_engaged=False, last_disengaged_perf_c=run_started_perf_c)
            self._is_engaged = engaged  # keeps BaseDetector._is_engaged in step
            self._context = new_context
        self._logger.verbose("new context: %s", new_context)
        if changed:
            self.property_changed(self.IS_ENGAGED, engaged, not engaged)
