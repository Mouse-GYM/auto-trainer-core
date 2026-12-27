import dataclasses

from autotrainer.core.configuration.alarm_detector import AlarmDetectorConfig
from autotrainer.core.configuration.detector import DetectorConfig


@dataclasses.dataclass
class AutoClampEvasionDetectorConfig(DetectorConfig):
    pellets_consumed_trigger: int = 3
    # how much pellets "consumed" in any way, without autoclamp engaged, to trigger the alarm detector


@dataclasses.dataclass
class AutoClampSelfDisengageDetectorConfig(DetectorConfig):
    self_disengage_trigger: int = 1
    # how many times the animal must break free of auto-clamp to engage the detector


@dataclasses.dataclass
class AnimalEvasionAlarmConfig(AlarmDetectorConfig):

    use: bool = True
    is_emergency_condition: bool = False
