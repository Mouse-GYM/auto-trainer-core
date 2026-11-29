from enum import IntEnum

from .legacy_repr import legacy_enum_repr


class AppTrainingMode(IntEnum):
    __repr__ = legacy_enum_repr("ApiTrainingMode")

    UNDEFINED = 0
    MANUAL = 100
    MANUAL_WITH_PROTOCOL = 200
    AUTOMATIC = 300
