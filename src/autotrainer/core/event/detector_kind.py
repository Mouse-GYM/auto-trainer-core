from enum import IntEnum

from .legacy_repr import legacy_enum_repr


class DetectorKind(IntEnum):
    __repr__ = legacy_enum_repr("ApiDetectorKind")

    # Environmental
    frontDoor = 101
    slidingDoor = 102

    # Animal Emergency
    # ---

    # Behavior Emergency
    loadCellThrash = 201
    audioThrash = 202

    # Device hardware
    deviceAckTimeOut = 401
    pelletStatusMessageInterruption = 411
    tunnelStatusMessageInterruption = 412

    # Jetson/Computer
    lowFreeDiskSpace = 501
    mainThreadFrozen = 511
    boardUnexpectedReset = 521

    # System maintenance
    pelletRefillCountExceeded = 601
    cageCleaningRequired = 610
    consecutivePelletLoadFailureExceeded = 620

    # Training Issues (non-emergency)
    animalAutoClampEvasion = 701
    animalAutoClampSelfDisengage = 702

    # Animal Welfare (non-emergency)
    animalLowPelletsConsumedPerDay = 801

    # TODO Not categorized into an alarm?
    pelletMisplaced = 301
