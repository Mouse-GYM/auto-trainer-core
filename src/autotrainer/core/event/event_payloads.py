"""
Typed payloads for :class:`EventKind` events.

Each ``*Context`` type mirrors the ``context`` mapping documented for one or more event kinds. They are
plain :class:`TypedDict`\\ s (the on-the-wire ``context`` is a JSON-style mapping) and are dicts at
runtime, so callers may construct them however is convenient.

When passing one to the overloaded :func:`autotrainer.core.event.build_event.build_event`, prefer the
TypedDict *constructor* form -- ``p.TrialStartedContext(session_id=..., trial_id=..., reason=...)`` --
over a bare dict literal. The constructor gives the argument the exact TypedDict type, which resolves
cleanly against ``build_event``'s per-kind ``@overload`` set (a bare dict literal must be
structurally coerced during overload resolution, which some type checkers -- notably PyCharm -- flag
with a spurious "missing type" warning). See :func:`build_event` for the full rationale.

Field types follow the placeholders used in the event docstrings: ``<uuidv4>`` / ``<uuid ...>`` ->
``UUID``, ``<string>`` -> ``str``, ``<int>`` -> ``int``, ``<float>`` -> ``float``, ``<bool>`` /
``<boolean>`` -> ``bool``. Payloads that are an existing status dataclass (``systemStatus`` ->
``SystemStatus``, ``detectorChanged`` -> ``DetectorStatus``, ``alarmChanged`` ->
``AlarmStatus``, ``animal*`` -> ``AnimalStatus``) are not redefined here; they are referenced
directly by ``build_event``.

Identifier fields documented as already stringified (``session_id``, ``batch_id``) are typed ``str``,
not ``UUID``.
"""
from enum import Enum
from typing import Any, List, Optional, Protocol, Sequence, TypedDict, Union

from typing_extensions import NotRequired
from uuid import UUID

from .alarm_kind import AlarmKind
from .application_mode import ApplicationMode
from .emergency_stop import EmergencyResumeReason, EmergencyStopReason
from .training_mode import AppTrainingMode
from .event_kind import PelletShiftSource

__all__ = [
    "Vector3Context", "SessionTrialContext", "AnalysisTrialContext", "TrialSeenContext", "ReasonContext",
    "CommandContext", "IsEnabledContext",
    "IsEngagedContext", "IntensityContext", "CountChangeContext", "TrainingPhaseContext",
    "EmergencyStopContext", "EmergencyResumeContext",
    "VersionContext", "ApplicationModeContext", "PropertyChangedContext",
    "ProjectChangedContext", "ProjectTrialChangedContext", "PelletHomeResetContext",
    "PelletDriftResetContext", "SessionStartedContext", "SessionEndedContext", "TrialStartedContext",
    "TrialEndedContext", "CaptureAnalysisResultLike", "BatchAnalysisStartedContext", "BatchAnalysisEndedContext",
    "BaselineContext",
    "FrequencyContext", "DelayContext", "ReleaseToneContext", "IntertrialSaveContext",
    "IntertrialErrorContext", "DayStartedContext", "ReachEventMethodLike", "ReachEventOutcomeLike",
    "ReachEventLike", "ReachEventDict",
    "TrialReachEventsContext",
    "IntertrialResponseDataLike", "IntertrialResponseDict", "IntertrialResponseContext",
    "PelletShiftContext", "TrainingModeContext", "TrainingPlanContext",
]


# --- Shared shapes ----------------------------------------------------------------------------------

class Vector3Context(TypedDict):
    """A 3-D vector.

    Fields:
        x: X component.
        y: Y component.
        z: Z component.
    """
    x: float
    y: float
    z: float


class SessionTrialContext(TypedDict):
    """Identifies a trial within a session; shared by trial-scoped events that carry no other data.

    Fields:
        session_id: The session the trial belongs to.
        trial_id: The trial identifier within the session.
    """
    session_id: str
    trial_id: int


class AnalysisTrialContext(SessionTrialContext):
    """Identifies a trial within a session for an analysis-phase event, plus the batch that produced it.
    Extends :class:`SessionTrialContext` (``session_id`` + ``trial_id``).

    Fields:
        batch_id: The stringified uuid v4 of the batch-analysis group this event was produced in, or
            ``None`` when there is no batch (inline analysis, or analysis disabled). The key is always
            present. Matches ``batch_id`` on the enclosing ``batchAnalysisStarted``/``batchAnalysisEnded``.
    """
    batch_id: Optional[str]


class TrialSeenContext(SessionTrialContext):
    """Identifies the trial for a first-sighting event — ``trialAnimalSeen`` / ``trialRightHandSeen`` /
    ``trialPelletSeen``. Extends :class:`SessionTrialContext` (``session_id`` + ``trial_id``).

    **DEPRECATED FIELD — ``batch_id``.** ``batch_id`` on these events is deprecated, ignored, and must not
    be read. First-sightings are emitted during capture, *before any batch exists*, so a ``batch_id`` here
    is meaningless — treat the event as carrying none, whatever value is present. The key is retained (and,
    like the rest of the payload, still required in the type) only so existing producers that populate it
    keep working unchanged; it will be removed later. Producers may put any value (``None`` is fine); new
    code should set ``None`` and consumers must ignore it. Structurally this is the same shape as
    :class:`AnalysisTrialContext`, so a value of either type is interchangeable at the call site — the
    difference is only this contract: here ``batch_id`` is meaningless. (The reliable, non-deprecated
    ``batch_id`` lives on the ``intertrial*`` and ``batchAnalysis*`` events, emitted inside the batch.)

    Fields:
        session_id: The session the trial belongs to.
        trial_id: The trial identifier within the session.
        batch_id: Deprecated and ignored — see above. Do not read it; set ``None``.
    """
    batch_id: Optional[str]  # DEPRECATED / ignored — retained only for backward compatibility; will be removed.


class ReasonContext(TypedDict):
    """A single free-text reason.

    Fields:
        reason: Why the event occurred.
    """
    reason: str


class CommandContext(TypedDict):
    """Correlates a hardware command with its acknowledgement.

    Fields:
        context: The uuid/context value returned from the auto-trainer-device command (and received back
            in the acknowledgement).
    """
    context: str


class IsEnabledContext(TypedDict):
    """Fields:
        is_enabled: The new enabled state, as seen in the behavior state-machine/algorithm.
    """
    is_enabled: bool


class IsEngagedContext(TypedDict):
    """Fields:
        is_engaged: The new engaged state.
    """
    is_engaged: bool


class IntensityContext(TypedDict):
    """Fields:
        intensity: Magnet intensity (see the emitting event kind for the specific stage it refers to).
    """
    intensity: float


class CountChangeContext(TypedDict):
    """A running counter update.

    Fields:
        change: The delta applied to the counter for this event.
        count: The new total after the change.
    """
    change: int
    count: int


class TrainingPhaseContext(TypedDict):
    """Fields:
        training_phase_id: The training phase this event refers to.
    """
    training_phase_id: UUID


# --- Core / System ----------------------------------------------------------------------------------

class EmergencyStopContext(TypedDict):
    """Fields:
        reason: Why the stop occurred. Free text, and unchanged: ``reason_code`` classifies the same stop,
            it does not replace this.
        reason_code: What stopped the run, as an :class:`EmergencyStopReason` — the machine-readable
            companion to ``reason``. Use ``unknown`` when the source does not match a known member.
        active_alarms: The active and enabled alarms. This can include alarms that may not be the initial
            cause of the stop, so long as they are active and enabled (must be enabled). May be empty when
            the source of the stop is the user button, rpc service, etc.
    """
    reason: str
    reason_code: EmergencyStopReason
    active_alarms: List[AlarmKind]


class EmergencyResumeContext(ReasonContext):
    """The ``emergencyResume`` payload. Extends :class:`ReasonContext` (free-text ``reason``) with the
    machine-readable cause; the two are additive, not alternatives.

    Fields:
        reason: Why the resume occurred. Free text, and unchanged.
        reason_code: What resumed the run, as an :class:`EmergencyResumeReason`. Use ``unknown`` when the
            source does not match a known member.
        resumed_alarms: The alarms that *auto-resumed* — cleared themselves, and by clearing lifted the
            emergency stop. It is not "the alarms this resume applies to": an alarm that is still engaged, or
            one that a person or another subsystem resumed past, never appears here. That makes
            ``alarm_monitor_resume`` the only ``reason_code`` expected to be non-empty; every other one is a
            resume that happened *despite* the alarm state rather than because of it, and sends ``[]`` — a
            user overriding at the button sends ``[]`` even with alarms still active (and can expect a fresh
            stop shortly if they were not really cleared). Always present, so consumers can read it
            unconditionally rather than defaulting a missing key.
    """
    reason_code: EmergencyResumeReason
    resumed_alarms: List[AlarmKind]


class VersionContext(TypedDict):
    """Fields:
        version: The application version string.
    """
    version: str


class ApplicationModeContext(TypedDict):
    """Fields:
        mode: The new application mode.
    """
    mode: ApplicationMode


class PropertyChangedContext(TypedDict):
    """Fields:
        target: Identifier of the object whose property changed.
        name: The property name.
        new_value: The new value (any JSON-serializable value).
        old_value: The previous value (any JSON-serializable value).
    """
    target: int
    name: str
    new_value: Any
    old_value: Any


class ProjectChangedContext(TypedDict):
    """Fields:
        root: Project root path.
        device_id: Device identifier.
        day: Day identifier.
        session_id: The current session id.
        trial_id: The current trial id after the root/day/device is set.
    """
    root: str
    device_id: str
    day: str
    session_id: str
    trial_id: int


class ProjectTrialChangedContext(TypedDict):
    """Fields:
        root: Project root path.
        session_id: The current session id.
        trial_id: The new current trial id.
    """
    root: str
    session_id: str
    trial_id: int


# --- Behavior ---------------------------------------------------------------------------------------

class PelletHomeResetContext(TypedDict):
    """Fields:
        cycles: The cycle count at which the periodic home reset was performed.
    """
    cycles: int


class PelletDriftResetContext(TypedDict):
    """Fields:
        drift: The x/y/z drift compensation that was exceeded.
    """
    drift: Vector3Context


class SessionStartedContext(TypedDict):
    """Fields:
        session_id: A unique identifier for the tunnel session — a v4 uuid stringified on construction,
            unique across all devices/instances to the extent uuid v4 allows.
        is_analysis_deferred: ``True`` if batch analysis for all trials happens after tunnel exit rather
            than inline with each trial (``False``).
    """
    session_id: str
    is_analysis_deferred: bool


class SessionEndedContext(TypedDict):
    """Fields:
        session_id: The session that ended.
        capture_trial_count: Total number of trials captured. This may include trials where analysis did not occur,
        either because live analysis is not enabled, or because requirements were not met (e.g. mouse not seen).
        analysis_trial_count: Total number of trials analyzed. When batch analysis is enabled this matches
            ``analysis_trial_count`` in ``batchAnalysisStarted``.  When not enabled, this will be the total number
            analyzed.
        failed_trial_count: Number of failed trials. When batch analysis is enabled this matches
            ``failed_trial_count`` in ``batchAnalysisEnded``.
    """
    session_id: str
    capture_trial_count: int
    analysis_trial_count: int
    failed_trial_count: int


class TrialStartedContext(TypedDict):
    """Fields:
        session_id: The session the trial belongs to.
        trial_id: The trial identifier.
        reason: Why the trial started.
    """
    session_id: str
    trial_id: int
    reason: str


class CaptureAnalysisResultLike(str, Enum):
    """The capture/analysis result of a trial — a mirror of ``autotrainer.core.interfaces.CaptureAnalysisResult``.

    Mirrors that class's members and string values so ``result`` can be type-checked here instead of typed
    as a bare ``str``. Same rationale and caveats as :class:`ReachEventMethodLike`: a ``str``-valued
    :class:`~enum.Enum` (the wire form is JSON, so it serializes to its value and stays interchangeable
    with the raw string), kept in sync with the core class by hand.
    """
    CAPTURE_ONLY = "capture_only"
    ANALYSIS_SUCCEEDED = "analysis_succeeded"
    ANALYSIS_FAILED = "analysis_failed"
    ANALYSIS_DELAYED = "analysis_delayed"


class TrialEndedContext(TypedDict):
    """Fields:
        session_id: The session the trial belongs to.
        trial_id: The trial identifier.
        result: The trial/analysis result (:class:`CaptureAnalysisResultLike`, e.g. ``CAPTURE_ONLY``,
            ``ANALYSIS_SUCCEEDED``, ``ANALYSIS_FAILED``, ``ANALYSIS_DELAYED``).
    """
    session_id: str
    trial_id: int
    result: CaptureAnalysisResultLike


class BatchAnalysisStartedContext(TypedDict):
    """Fields:
        session_id: The session whose trials are being analyzed.
        batch_id: The stringified uuid v4 identifying this batch-analysis group. A session may run more than
            one batch; each Started/Ended bracket shares one ``batch_id``, and every analysis-phase event
            produced by the batch carries the same value.
        analysis_trial_count: Number of trials in the batch (the total number going through analysis).
    """
    session_id: str
    batch_id: str
    analysis_trial_count: int


class BatchAnalysisEndedContext(TypedDict):
    """Fields:
        session_id: The session whose batch analysis finished.
        batch_id: The stringified uuid v4 of the batch that finished (matches its ``batchAnalysisStarted``).
        analysis_trial_count: Number of trials that went through analysis in the batch — the same value as
            ``analysis_trial_count`` in the matching ``batchAnalysisStarted``. Repeated here so consumers can
            derive the successful count (``analysis_trial_count - failed_trial_count``) without correlating back
            to the start event.
        failed_trial_count: Number of trials that failed analysis.
    """
    session_id: str
    batch_id: str
    analysis_trial_count: int
    failed_trial_count: int


class BaselineContext(TypedDict):
    """Fields:
        baseline: The baseline magnet intensity (the UI "make baseline" value, not a hardware command).
    """
    baseline: float


class FrequencyContext(TypedDict):
    """Fields:
        frequency: The release-tone frequency.
    """
    frequency: float


class DelayContext(TypedDict):
    """Fields:
        delay: The release delay.
    """
    delay: float


class ReleaseToneContext(TypedDict):
    """Fields:
        frequency: The release-tone frequency.
        duration: The release-tone duration.
    """
    frequency: float
    duration: float


# --- Intertrial analysis ----------------------------------------------------------------------------

class IntertrialSaveContext(TypedDict):
    """Fields:
        session_id: The session the trial belongs to.
        trial_id: The trial identifier.
        batch_id: The stringified uuid v4 of the batch that produced this event, or ``None`` when there is
            no batch (inline analysis, or analysis disabled).
        location: Where the segmentation/detection output was saved.
    """
    session_id: str
    trial_id: int
    batch_id: Optional[str]
    location: str


class IntertrialErrorContext(TypedDict):
    """An intertrial segmentation/detection error.

    Sending this is assumed to also indicate the corresponding non-error event (the ``*End`` of a
    begin/end pair, or the ``*Save`` it replaces), which need not be sent separately.

    Fields:
        session_id: The session the trial belongs to.
        trial_id: The trial identifier.
        batch_id: The stringified uuid v4 of the batch that produced this event, or ``None`` when there is
            no batch (inline analysis, or analysis disabled).
        error: Error description.
    """
    session_id: str
    trial_id: int
    batch_id: Optional[str]
    error: str


# --- Pellet / reach counts and analysis -------------------------------------------------------------

class DayStartedContext(TypedDict):
    """Fields:
        date: Number of seconds since the epoch (e.g. ``datetime.now(timezone.utc).timestamp()``).
        day_path: Absolute path to the new day's directory that just started — the expected ``day_path`` for
            that day, analogous to :attr:`ProjectStatus.day_path`. Optional: omitted when not known (and
            absent from older production events that predate this field).
    """
    date: float
    day_path: NotRequired[str]


class ReachEventMethodLike(str, Enum):
    """The reach method — a mirror of ``autotrainer.core.reach_event.ReachEventMethod``.

    Mirrors that class's string values so ``method`` fields can be type-checked here instead of typed as a
    bare ``str``. It is intentionally a ``str``-valued :class:`~enum.Enum` (unlike the plain-class original,
    which avoids being an enum so its members survive pickling into saved h5 files); on the wire these
    events are JSON, so a ``str`` enum serializes to its value and stays interchangeable with the raw
    string. It must be kept in sync with the core class by hand.
    """
    NONE = "none"
    OTHER = "other"
    RIGHT_HAND = "right_hand"
    LEFT_HAND = "left_hand"
    TONGUE = "tongue"


class ReachEventOutcomeLike(str, Enum):
    """The reach outcome — a mirror of ``autotrainer.core.reach_event.ReachEventOutcome``.

    Same rationale and caveats as :class:`ReachEventMethodLike`: a ``str``-valued enum kept in sync by hand.
    """
    NONE = "none"
    STALLED = "stalled"
    MISSED = "missed"
    DROPPED = "dropped"
    GRABBED = "grabbed"
    EATEN = "eaten"


class ReachEventLike(Protocol):
    """Structural type for a single reach event, matched by ``autotrainer.core.ReachEvent``.

    Anything exposing these read-only properties satisfies it, so callers may put
    ``autotrainer.core.ReachEvent`` instances straight into ``trial_reach_events`` with no conversion to
    :class:`ReachEventDict`. On send,
    :func:`autotrainer.api.util.prepare_for_serialization` turns each dataclass instance into its wire
    dict, so nothing else is required. Each property is documented on itself below.
    """

    @property
    def init(self) -> int:
        """Reach initiation frame index (may be negative)."""
        ...

    @property
    def end(self) -> Optional[int]:
        """Reach end frame index, or ``None`` if unknown."""
        ...

    @property
    def max(self) -> Optional[int]:
        """Frame index of maximum extension, or ``None`` if unknown."""
        ...

    @property
    def method(self) -> str:
        """Reach method. Typed ``str`` (not :class:`ReachEventMethodLike`) on purpose: this Protocol exists to
        be satisfied structurally by ``autotrainer.core.ReachEvent``, whose ``method`` is a plain ``str``.
        Narrowing to the enum would make ``core.ReachEvent`` fail the match (``str`` is not assignable to
        the narrower enum). Values are still the :class:`ReachEventMethodLike` strings (``"right_hand"``,
        ``"left_hand"``, ``"tongue"``, ``"none"``, ``"other"``); a ``ReachEventMethodLike`` member also
        satisfies this since it subclasses ``str``."""
        ...

    @property
    def outcome(self) -> str:
        """Reach outcome. Same rationale as ``method``; the values are the :class:`ReachEventOutcomeLike`
        strings (``"eaten"``, ``"grabbed"``, ``"dropped"``, ``"missed"``, ``"stalled"``, ``"none"``)."""
        ...

    @property
    def delay_since_presented(self) -> float:
        """Seconds between pellet presentation and the reach."""
        ...


class ReachEventDict(TypedDict):
    """Dict form of a reach event, mirroring ``autotrainer.core.ReachEvent`` for callers who build the
    payload by hand. A :class:`ReachEventLike` object (e.g. ``autotrainer.core.ReachEvent``) may be used
    instead; both are accepted in ``trial_reach_events``.

    Fields:
        init: Reach initiation frame index (may be negative).
        end: Reach end frame index, or ``None`` if unknown.
        max: Frame index of maximum extension, or ``None`` if unknown.
        method: Reach method (:class:`ReachEventMethodLike`, e.g. ``RIGHT_HAND``, ``LEFT_HAND``, ``TONGUE``,
            ``NONE``, ``OTHER``).
        outcome: Reach outcome (:class:`ReachEventOutcomeLike`, e.g. ``EATEN``, ``GRABBED``, ``DROPPED``,
            ``MISSED``, ``STALLED``, ``NONE``).
        delay_since_presented: Seconds between pellet presentation and the reach.
    """
    init: int
    end: Optional[int]
    max: Optional[int]
    method: ReachEventMethodLike
    outcome: ReachEventOutcomeLike
    delay_since_presented: float


class TrialReachEventsContext(TypedDict):
    """Fields:
        session_id: The session the trial belongs to.
        trial_id: The trial identifier.
        batch_id: The stringified uuid v4 of the batch that produced this event, or ``None`` when there is
            no batch (inline analysis, or analysis disabled).
        trial_reach_events: The trial's reach events (same content as the ``trial_reaches`` property on
            BehaviorAlgorithm). Each element may be an ``autotrainer.core.ReachEvent`` (any
            :class:`ReachEventLike`) or a :class:`ReachEventDict`; a ``List[ReachEvent]`` may be passed
            as-is. ``Sequence`` (rather than ``List``) keeps it covariant so a ``List[ReachEvent]`` is
            accepted without a type error.
    """
    session_id: str
    trial_id: int
    batch_id: Optional[str]
    trial_reach_events: Sequence[Union[ReachEventLike, ReachEventDict]]


class IntertrialResponseDataLike(Protocol):
    """Structural type for a single intertrial response, matched by
    ``autotrainer.inference.analysis.IntertrialResponse``.

    Anything exposing these read-only properties satisfies it, so callers may put ``IntertrialResponse``
    instances straight into ``response_data`` with no conversion to :class:`IntertrialResponseDict` — and
    this avoids importing ``autotrainer.inference``, which core does not depend on. On send,
    :func:`autotrainer.api.util.prepare_for_serialization` turns each dataclass instance — and its nested reach events and offset tuples — into its wire form, so nothing else
    is required. Each property is documented on itself below.
    """

    @property
    def rh_max_vp_list(self) -> Sequence[Optional[Sequence[float]]]:
        """Right-hand max-reach vantage points, each an ``(x, y, z)`` relative offset, or ``None`` when the
        offset could not be determined. Typed ``Sequence[float]`` (not a concrete vector) so
        ``autotrainer.core.Offset3DTuple`` — a ``(x, y, z)`` namedtuple — satisfies it structurally."""
        ...

    @property
    def reach_events(self) -> Sequence[ReachEventLike]:
        """Hand reaches (right and left). Typed :class:`ReachEventLike` so a
        ``List[autotrainer.core.ReachEvent]`` satisfies it structurally; see that type for the ``method`` /
        ``outcome`` string values."""
        ...

    @property
    def other_events(self) -> Sequence[ReachEventLike]:
        """Non-hand-based events; same element type as :attr:`reach_events`."""
        ...

    @property
    def hand_events(self) -> Sequence[ReachEventLike]:
        """Hand-based non-reach events; same element type as :attr:`reach_events`."""
        ...

    @property
    def food_consumed(self) -> int:
        """Total pellets consumed during the trial/session."""
        ...

    @property
    def successful_reaches(self) -> int:
        """Number of successful (right-hand) reaches."""
        ...

    @property
    def total_reaches(self) -> int:
        """Total reaches across both hands."""
        ...


class IntertrialResponseDict(TypedDict):
    """Dict form of a single intertrial response, mirroring ``autotrainer.inference.analysis.IntertrialResponse``
    for callers who build the payload by hand. A :class:`IntertrialResponseDataLike` object (e.g. an
    ``IntertrialResponse``) may be used instead; both are accepted in ``response_data`` and produce the same
    wire shape.

    Fields:
        rh_max_vp_list: Right-hand max-reach vantage points, each an ``(x, y, z)`` relative offset or
            ``None``. (A core ``Offset3DTuple`` serializes to the same ``[x, y, z]`` array.)
        reach_events: Hand reaches (right and left). Each element may be an ``autotrainer.core.ReachEvent``
            (any :class:`ReachEventLike`) or a :class:`ReachEventDict`.
        other_events: Non-hand-based events; same element type as ``reach_events``.
        hand_events: Hand-based non-reach events; same element type as ``reach_events``.
        food_consumed: Total pellets consumed during the trial/session.
        successful_reaches: Number of successful (right-hand) reaches.
        total_reaches: Total reaches across both hands.

    Note: the source ``IntertrialResponse`` also carries a deprecated ``pellets_presented`` (superseded by
    the pellet-presented event). It is intentionally omitted here; a real ``IntertrialResponse`` still has
    the field and it rides over the wire, but nothing consumes it.
    """
    rh_max_vp_list: Sequence[Optional[Sequence[float]]]
    reach_events: Sequence[Union[ReachEventLike, ReachEventDict]]
    other_events: Sequence[Union[ReachEventLike, ReachEventDict]]
    hand_events: Sequence[Union[ReachEventLike, ReachEventDict]]
    food_consumed: int
    successful_reaches: int
    total_reaches: int


class IntertrialResponseContext(TypedDict):
    """Fields:
        session_id: The session the trial belongs to.
        trial_id: The trial identifier.
        batch_id: The stringified uuid v4 of the batch that produced this event, or ``None`` when there is
            no batch (inline analysis, or analysis disabled).
        response_data: The trial's intertrial response. It may be an
            ``autotrainer.inference.analysis.IntertrialResponse`` (any :class:`IntertrialResponseDataLike`)
            or a :class:`IntertrialResponseDict`; a ``List[IntertrialResponse]`` may be passed as-is.
            ``Sequence`` (rather than ``List``) keeps it covariant so that is accepted without a type error.
    """
    session_id: str
    trial_id: int
    batch_id: Optional[str]
    response_data: Union[IntertrialResponseDataLike, IntertrialResponseDict]


class PelletShiftContext(TypedDict):
    """Fields:
        session_id: The session the trial belongs to.
        trial_id: The trial identifier.
        batch_id: The stringified uuid v4 of the batch that produced this event, or ``None`` when there is
            no batch (inline analysis, or analysis disabled).
        source: What drove the pellet shift.
        shift: The x/y/z shift.
        deferred: ``True`` if the shift was discarded/replaced rather than applied.
    """
    session_id: str
    trial_id: int
    batch_id: Optional[str]
    source: PelletShiftSource
    shift: Vector3Context
    deferred: bool


# --- Training ---------------------------------------------------------------------------------------

class TrainingModeContext(TypedDict):
    """Fields:
        training_mode: The new training mode.
    """
    training_mode: AppTrainingMode


class TrainingPlanContext(TypedDict):
    """Fields:
        training_plan_id: The loaded training plan.
    """
    training_plan_id: UUID
