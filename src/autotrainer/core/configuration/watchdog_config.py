
import math
import dataclasses
from typing import Optional, Dict

from autotrainer.core.configuration.detector import GroupSubDetectorConfig


@dataclasses.dataclass
class WatchdogItemDetectorConfig(GroupSubDetectorConfig):

    override_timeout_trigger_delay: Optional[float] = None


@dataclasses.dataclass
class WatchdogConfig(GroupSubDetectorConfig):

    timeout_trigger_delay: float = 5  # seconds
    # if watchdog perf counter older than this then trigger watchdog

    items_override_trigger_delay: Dict[str, float] = dataclasses.field(default_factory=dict)
    # custom item thresholds

    def __post_init__(self):
        if not math.isfinite(self.timeout_trigger_delay) or self.timeout_trigger_delay <= 0:
            raise ValueError(f"invalid timeout_trigger_delay: {self.timeout_trigger_delay!r}")
        if self.items_override_trigger_delay is None:  # convenience
            self.items_override_trigger_delay = {}
        for name, delay in self.items_override_trigger_delay.items():
            if not isinstance(delay, (int, float)) or not math.isfinite(delay) or delay <= 0:
                raise ValueError(f"invalid watchdog trigger delay for {name!r}: {delay!r}")
