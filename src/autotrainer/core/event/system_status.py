from dataclasses import dataclass
from typing import List, Optional

from .application_mode import ApplicationMode
from .alarm_kind import AlarmKind
from .detector_kind import DetectorKind
from .training_mode import AppTrainingMode


@dataclass(frozen=True)
class ProjectStatus:
    day_path: str   # Absolute path to the current day's directory (currently `location` out of get_day_path())
    trial_id: int   # The 143 of `trial143`
    session_id: str # The uuid session id.


@dataclass(frozen=True)
class DetectorStatus:
    detector_id: DetectorKind
    is_active: bool
    is_enabled: bool


@dataclass(frozen=True)
class AlarmStatus:
    alarm_id: AlarmKind
    is_active: bool
    is_enabled: bool
    is_auto_resume_enabled: bool = False
    is_stop_condition: bool = False


@dataclass(frozen=True)
class TunnelDeviceStatus:
    magnet_intensity: float
    is_gate_open: bool = False
    is_fan_on: bool = False


@dataclass(frozen=True)
class PelletDeviceStatus:
    dcs_send_x: float
    dcs_send_y: float
    dcs_send_z: float

    dcs_x: float = 0.0
    dcs_y: float = 0.0
    dcs_z: float = 0.0

    load_arm: float = 0.0
    barrier_arm: float = 0.0

    is_barrier_arm_active: bool = False

    # Settings, each set by the like-named ApiCommand in the 1000-1099 range.
    is_home_on_excessive_drift_enabled: bool = False
    is_tunnel_sweep_enabled: bool = False


@dataclass(frozen=True)
class ReachStatus:
    pellets_presented: int = 0
    pellets_consumed: int = 0
    reaches: int = 0
    successful_reaches: int = 0


@dataclass(frozen=True)
class BehaviorStatus:
    baseline_magnet_intensity: float
    reaches: ReachStatus

    # Settings, each set by the like-named ApiCommand in the 1000-1099 range.  A setting keeps its value while
    # whatever gates it is off, so these report what is configured rather than what is currently in force.
    is_live_analysis_enabled: bool = False
    is_pellet_delivery_enabled: bool = False
    is_pellet_cover_enabled: bool = False
    is_intertrial_pellet_shift_enabled: bool = False
    is_triangle_pellet_distance_detection_enabled: bool = False
    is_auto_close_gate_on_intertrial_enabled: bool = False
    is_auto_clamp_enabled: bool = False
    is_batch_trials_enabled: bool = False


@dataclass(frozen=True)
class AnimalStatus:
    identifier: str
    name: str

    dcs_send_x: float
    dcs_send_y: float
    dcs_send_z: float

    target_y_limit: Optional[float]

    reach_status_total: ReachStatus
    reach_status_day: ReachStatus


@dataclass(frozen=True)
class SystemStatus:
    application_mode: ApplicationMode
    training_mode: AppTrainingMode

    animal: Optional[AnimalStatus]

    project: ProjectStatus

    alarms: List[AlarmStatus]
    detectors: List[DetectorStatus]

    pellet_device: PelletDeviceStatus
    tunnel_device: TunnelDeviceStatus

    behavior: BehaviorStatus
