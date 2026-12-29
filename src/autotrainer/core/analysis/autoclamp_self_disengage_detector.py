import dataclasses
import math
from typing import Any, List, Optional, Tuple

from autotrainer.core.event import DetectorKind

from autotrainer.core.analysis.detector import BaseDetector
from autotrainer.core.analysis.headbar_switch_monitor import HeadbarSwitchMonitor
from autotrainer.core.configuration.autoclamp_evasion_config import AutoClampSelfDisengageDetectorConfig

# (message, args) decided under the lock, logged after it is released
_DebugLogs = List[Tuple[str, Tuple[Any, ...]]]


@dataclasses.dataclass
class _ClampEngagement:
    engaged_perf_c: float
    release_started_perf_c: float = math.inf
    # an opening reported late still proves the switch when recorded between the previous start and this one
    previous_engaged_perf_c: float = -math.inf
    switch_was_open: bool = False  # the switch read open since the previous engagement started
    qualified: bool = False  # the switch, shown to work, decides this engagement instead of the tunnel exit
    counted: bool = False  # an engagement yields at most one break-free


class AutoClampSelfDisengageDetector(BaseDetector[AutoClampSelfDisengageDetectorConfig]):
    """Counts at most one break-free per auto-clamp engagement.

    Where the headbar switch was shown to work for an engagement, the switch opening while the clamp held the animal
    counts it. Otherwise a tunnel exit made while the clamp held the animal does. All times are get_perf_now() values.
    """

    SELF_DISENGAGE_COUNT = "self_disengage_count"

    config_cls = AutoClampSelfDisengageDetectorConfig
    detector_api_kind = DetectorKind.animalAutoClampSelfDisengage

    def __init__(self, *, headbar_switch_monitor: HeadbarSwitchMonitor):
        super().__init__()
        self._headbar_switch_monitor = headbar_switch_monitor
        self._self_disengage_count: int = 0
        # all those of the current tunnel visit: an exit is reported late, so it can belong to an earlier one
        self._clamp_engagements: List[_ClampEngagement] = []
        # survives exits and forget_clamp_engagements(): -inf means "since startup"
        self._previous_engaged_perf_c = -math.inf
        self._handled_switch_closed_perf_c = -math.inf
        self._handled_switch_opened_perf_c = -math.inf
        self._running = True  # always "active"
        headbar_switch_monitor.property_changed += self._on_headbar_switch_property_changed

    def stop(self):
        pass  # keep always active

    def _check_state(self) -> Optional[float]:
        # a trigger below 1 would engage at a count of 0, and no reset could clear it
        self.is_engaged = self._self_disengage_count >= max(1, self._config.self_disengage_trigger)
        return None

    def on_clamp_engaged(self, perf_c: float):
        with self._lock:
            switch = self._headbar_switch_monitor.context
            switch_was_open = switch.was_disengaged_since(self._previous_engaged_perf_c)
            engagement = _ClampEngagement(
                perf_c, previous_engaged_perf_c=self._previous_engaged_perf_c, switch_was_open=switch_was_open,
                qualified=switch_was_open and switch.is_engaged)
            self._clamp_engagements.append(engagement)
            self._previous_engaged_perf_c = perf_c
        if engagement.qualified:
            self._logger.debug("clamp engaged at %.3f: qualified by the headbar switch", perf_c)

    def on_clamp_release_started(self, perf_c: float):
        with self._lock:
            # a staged release reports its completion too: only its start says when the animal was let go
            if self._clamp_engagements and math.isinf(self._clamp_engagements[-1].release_started_perf_c):
                self._clamp_engagements[-1].release_started_perf_c = perf_c

    def on_tunnel_exit(self, left_perf_c: float):
        """left_perf_c is when the animal left, which is earlier than when the load cell reported it."""
        logs: _DebugLogs = []
        with self._lock:
            opening_counts = self._catch_up_with_switch(logs)
            exit_counts = False
            ignored: Optional[_ClampEngagement] = None
            for engagement in self._clamp_engagements:
                if not engagement.engaged_perf_c <= left_perf_c < engagement.release_started_perf_c:
                    continue
                if not engagement.qualified:
                    exit_counts = True
                elif not engagement.counted and ignored is None:
                    ignored = engagement
            self._clamp_engagements.clear()
        self._log_debug(logs)
        if opening_counts:
            self._count_break_free("the headbar switch opened")
        if exit_counts:
            self._count_break_free("tunnel exit")
        elif ignored is not None:
            self._logger.warning(
                "tunnel exit at %.3f not counted as a break-free: the headbar switch did not open while the clamp"
                " engaged at %.3f held the animal (possible false load cell exit)", left_perf_c, ignored.engaged_perf_c)

    def forget_clamp_engagements(self):
        with self._lock:
            self._clamp_engagements.clear()

    def _on_headbar_switch_property_changed(self, name: str, _value, _prev):
        if name != HeadbarSwitchMonitor.IS_ENGAGED:
            return
        try:
            logs: _DebugLogs = []
            with self._lock:
                broke_free = self._catch_up_with_switch(logs)
            self._log_debug(logs)
            if broke_free:
                self._count_break_free("the headbar switch opened")
        except Exception as err:
            # runs inline in SensorAnalysis.measurements_received: never keep a batch of readings from being processed
            self._logger.exception("failed to handle a headbar switch change: %s", err)

    def _catch_up_with_switch(self, logs: _DebugLogs) -> bool:
        """Applies the switch changes not handled yet, in the order of their recorded times; call with the lock held.

        A notification can reach the detector after an exit took the lock, and the monitor's first open evaluation
        sends none. Reading the monitor's context here, from the notification handler and from on_tunnel_exit, makes
        every decision depend on recorded times, never on which thread took the lock first. Returns whether an
        opening was a break-free.
        """
        switch = self._headbar_switch_monitor.context
        changes: List[Tuple[float, bool]] = []  # (recorded time, closed), each not handled yet
        closed_perf_c, opened_perf_c = switch.last_engaged_perf_c, switch.last_disengaged_perf_c
        # -inf is the "never" sentinel, never a change
        if closed_perf_c != -math.inf and closed_perf_c != self._handled_switch_closed_perf_c:
            changes.append((closed_perf_c, True))
        if opened_perf_c != -math.inf and opened_perf_c != self._handled_switch_opened_perf_c:
            changes.append((opened_perf_c, False))
        broke_free = False
        # oldest first: a silent first opening proves the switch before the closing after it qualifies an engagement
        for change_perf_c, closed in sorted(changes):
            if closed:
                self._handled_switch_closed_perf_c = change_perf_c
                self._on_switch_closed(change_perf_c, logs)
            else:
                self._handled_switch_opened_perf_c = change_perf_c
                broke_free |= self._on_switch_opened(change_perf_c, logs)
        return broke_free

    def _on_switch_closed(self, closed_perf_c: float, logs: _DebugLogs):
        for engagement in self._clamp_engagements:
            # a switch closing after the release has started is not part of the engagement
            if engagement.switch_was_open and not engagement.qualified \
                    and closed_perf_c < engagement.release_started_perf_c:
                engagement.qualified = True
                logs.append(("clamp engaged at %.3f: qualified by the headbar switch closing at %.3f",
                             (engagement.engaged_perf_c, closed_perf_c)))

    def _on_switch_opened(self, opened_perf_c: float, logs: _DebugLogs) -> bool:
        for engagement in self._clamp_engagements:
            # the monitor lags: an opening recorded before the engagement started can be reported after it
            if not engagement.switch_was_open \
                    and engagement.previous_engaged_perf_c <= opened_perf_c <= engagement.engaged_perf_c:
                engagement.switch_was_open = True
                logs.append(("clamp engaged at %.3f: headbar switch shown to open, at %.3f",
                             (engagement.engaged_perf_c, opened_perf_c)))
        broke_free = False
        for engagement in self._clamp_engagements:
            if not engagement.qualified or engagement.counted:
                continue
            if opened_perf_c < engagement.engaged_perf_c:
                # the closed state the engagement relied on ended before it started: only the monitor's lag made
                # the switch look closed then, so the tunnel exit decides it again
                engagement.qualified = False
                logs.append(("clamp engaged at %.3f: qualification withdrawn, the headbar switch opened at %.3f",
                             (engagement.engaged_perf_c, opened_perf_c)))
            elif opened_perf_c < engagement.release_started_perf_c:
                engagement.counted = True
                broke_free = True
        return broke_free

    def _log_debug(self, logs: _DebugLogs):
        for msg, args in logs:
            self._logger.debug(msg, *args)

    def _count_break_free(self, reason: str):
        self._logger.notice("animal broke free of auto-clamp: %s", reason)
        self.self_disengage_count += 1

    @property
    def self_disengage_count(self) -> int:
        return self._self_disengage_count

    @self_disengage_count.setter
    def self_disengage_count(self, value: int):
        prev, self._self_disengage_count = self._self_disengage_count, value
        if value != prev:
            self._logger.debug("set self_disengage_count=%s prev=%s", value, prev)
            self.property_changed(self.SELF_DISENGAGE_COUNT, value, prev)
            self.check_state()
