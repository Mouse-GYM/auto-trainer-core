import dataclasses
import math
from typing import List, Optional

from autotrainer.core.event import DetectorKind

from autotrainer.core.analysis.detector import BaseDetector
from autotrainer.core.configuration.autoclamp_evasion_config import AutoClampSelfDisengageDetectorConfig


@dataclasses.dataclass
class _ClampEngagement:
    engaged_perf_c: float
    release_started_perf_c: float = math.inf


class AutoClampSelfDisengageDetector(BaseDetector[AutoClampSelfDisengageDetectorConfig]):
    """Counts tunnel exits made while auto-clamp still held the animal.

    All times are get_perf_now() values.
    """

    SELF_DISENGAGE_COUNT = "self_disengage_count"

    config_cls = AutoClampSelfDisengageDetectorConfig
    detector_api_kind = DetectorKind.animalAutoClampSelfDisengage

    def __init__(self):
        super().__init__()
        self._self_disengage_count: int = 0
        # all those of the current tunnel visit: an exit is reported late, so it can belong to an earlier one
        self._clamp_engagements: List[_ClampEngagement] = []
        self._running = True  # always "active"

    def stop(self):
        pass  # keep always active

    def _check_state(self) -> Optional[float]:
        # a trigger below 1 would engage at a count of 0, and no reset could clear it
        self.is_engaged = self._self_disengage_count >= max(1, self._config.self_disengage_trigger)
        return None

    def on_clamp_engaged(self, perf_c: float):
        with self._lock:
            self._clamp_engagements.append(_ClampEngagement(perf_c))

    def on_clamp_release_started(self, perf_c: float):
        with self._lock:
            # a staged release reports its completion too: only its start says when the animal was let go
            if self._clamp_engagements and math.isinf(self._clamp_engagements[-1].release_started_perf_c):
                self._clamp_engagements[-1].release_started_perf_c = perf_c

    def on_tunnel_exit(self, left_perf_c: float):
        """left_perf_c is when the animal left, which is earlier than when the load cell reported it."""
        with self._lock:
            broke_free = any(
                engagement.engaged_perf_c <= left_perf_c < engagement.release_started_perf_c
                for engagement in self._clamp_engagements
            )
            self._clamp_engagements.clear()
        if broke_free:
            self._logger.notice("animal broke free of auto-clamp")
            self.self_disengage_count += 1

    def forget_clamp_engagements(self):
        with self._lock:
            self._clamp_engagements.clear()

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
