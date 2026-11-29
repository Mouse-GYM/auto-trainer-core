from enum import IntEnum

from .legacy_repr import legacy_enum_repr


class EmergencyStopReason(IntEnum):
    __repr__ = legacy_enum_repr("ApiEmergencyStopReason")

    unknown = 0
    alarm_monitor = 101
    diamond_coord_check = 201
    user_button = 301
    rpc_service = 401


class EmergencyResumeReason(IntEnum):
    __repr__ = legacy_enum_repr("ApiEmergencyResumeReason")

    unknown = 0
    alarm_monitor_resume = 101
    alarm_monitor_status_change = 201  # "alarm-monitor-no-valid-condition-remaining" reason
    user_button = 301
    rpc_service = 401
