from enum import IntEnum

from .legacy_repr import legacy_enum_repr


class AlarmKind(IntEnum):
    __repr__ = legacy_enum_repr("ApiAlarmKind")

    # Environmental
    externalDoors = 101

    # Animal Emergency
    animalMissing = 201
    animalImmobile = 210

    # Behavior Emergency
    thrashing = 301

    # Device hardware
    deviceCommunication = 401

    # Jetson/Computer
    systemFault = 501

    # System maintenance
    systemMaintenance = 601

    # Training Issues (non-emergency)
    animalEvasion = 701

    # Animal Welfare (non-emergency)
    animalWelfare = 801
