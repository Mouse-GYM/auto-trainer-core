from typing import Optional

from autotrainer.core.event import AlarmKind
from autotrainer.core.analysis.alarm_detector import AlarmDetector
from autotrainer.core.configuration.device_comm_alarm_config import DeviceCommAlarmConfig


class DeviceCommAlarm(AlarmDetector[DeviceCommAlarmConfig]):

    config_cls = DeviceCommAlarmConfig
    alarm_api_kind = AlarmKind.deviceCommunication

    def _check_state(self, *, force: bool=False) -> Optional[float]:
        pass
        # is_engaged is set/handled externally via hardware_model
