from enum import IntEnum

from .legacy_repr import legacy_enum_repr


class ApplicationMode(IntEnum):
    __repr__ = legacy_enum_repr("ApiApplicationMode")

    IDLE = 0
    RUNNING = 100
    IN_DEVICE = 200
    IN_TRAINING = 300
    CALIBRATION_DCS = 1000
    CALIBRATION_3D = 1100
