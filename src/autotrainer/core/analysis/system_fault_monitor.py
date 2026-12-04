import enum

from autotrainer.core.event import AlarmKind
from .alarm_detector import AlarmDetector
from .detector import GroupBaseDetector, BaseDetector

from ..configuration.system_fault_config import SystemFaultConfig


class SystemFaultReason(str, enum.Enum):

    FREE_DISK_SPACE = "free_disk_space"
    WATCHDOG = "watchdog"
    BOARDS_HARDWARE_RESET = "boards_hardware_reset"


class SystemFaultAlarm(GroupBaseDetector[SystemFaultConfig, BaseDetector], AlarmDetector[SystemFaultConfig]):

    config_cls = SystemFaultConfig
    alarm_api_kind = AlarmKind.systemFault
