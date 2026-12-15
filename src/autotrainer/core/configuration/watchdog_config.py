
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
