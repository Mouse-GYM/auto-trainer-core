
import math
import dataclasses
from collections.abc import Mapping
from typing import Any, Optional, Dict

from autotrainer.core.configuration.detector import GroupSubDetectorConfig


def _check_trigger_delay(label: str, delay: Any) -> None:
    # bool is an int subclass, and YAML reads true, yes and on as True: none of them is a delay
    if isinstance(delay, bool) or not isinstance(delay, (int, float)) or not math.isfinite(delay) or delay <= 0:
        raise ValueError(f"invalid {label}: {delay!r}")


@dataclasses.dataclass
class WatchdogItemDetectorConfig(GroupSubDetectorConfig):

    override_timeout_trigger_delay: Optional[float] = None  # seconds; None means not set

    def __post_init__(self):
        if self.override_timeout_trigger_delay is not None:
            _check_trigger_delay("override_timeout_trigger_delay", self.override_timeout_trigger_delay)


@dataclasses.dataclass
class WatchdogConfig(GroupSubDetectorConfig):

    timeout_trigger_delay: float = 5  # seconds
    # if watchdog perf counter older than this then trigger watchdog

    items_override_trigger_delay: Dict[str, float] = dataclasses.field(default_factory=dict)
    # seconds, keyed by the name an item is registered under. The file holds these keys in camelCase, so a name
    # works only if converting it to camelCase and back leaves it unchanged: every WatchdogItems value, camera.left
    # and cam1 do; cam_1, PoseProcess and test-watchdog do not.

    def __post_init__(self):
        if self.items_override_trigger_delay is None:  # convenience
            self.items_override_trigger_delay = {}
        self.validate()

    def validate(self) -> None:
        """Raise ValueError naming the first invalid threshold. The YAML representer calls this as well, so a value
        assigned after construction fails the save instead of being written."""
        _check_trigger_delay("timeout_trigger_delay", self.timeout_trigger_delay)
        overrides = self.items_override_trigger_delay
        if not isinstance(overrides, Mapping):
            raise ValueError(f"invalid items_override_trigger_delay: expected a mapping of item name to seconds, "
                             f"got {overrides!r}")
        for name, delay in overrides.items():
            _check_trigger_delay(f"watchdog trigger delay for {name!r}", delay)
