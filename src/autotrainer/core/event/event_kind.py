from enum import IntEnum

from .legacy_repr import legacy_enum_repr


class PelletShiftSource(IntEnum):
    __repr__ = legacy_enum_repr("ApiPelletShiftSource")

    REACH_FAILURES = 1
    TONGUE_EATEN = 2


class EventKind(IntEnum):
    """
    0000-0999 Core/System
    1000-1999 Behavior
    2000-2999 Device
    3000-3999 Inference
    4000-4999 Analysis
    5000-5999 Training
    6000-6999 Detectors & Alarms
    7000-7999 Animal
    9000-9999 Application

    Each member documents its payload as ``Payload: <type>`` where ``<type>`` is ``None``, a ``*Context``
    TypedDict from :mod:`autotrainer.core.event.event_payloads`, or a status dataclass. The field
    shapes live on those payload types; use :func:`autotrainer.core.event.build_event.build_event` to
    construct an event with its payload type-checked against the kind.
    """
    __repr__ = legacy_enum_repr("ApiEventKind")

    # Core/System
    emergencyStop = 101
    """Payload: EmergencyStopContext"""
    emergencyResume = 102
    """Payload: EmergencyResumeContext"""

    applicationLaunched = 201
    """Payload: VersionContext"""
    applicationTerminating = 202
    """Payload: ReasonContext"""

    applicationModeChanged = 301
    """Payload: ApplicationModeContext"""
    calibrationDcsCompleted = 311
    """Payload: None"""
    calibrationDcsFailed = 312
    """Payload: ReasonContext"""
    calibration3dCompleted = 321
    """Payload: None"""
    calibration3dFailed = 322
    """Payload: ReasonContext"""

    propertyChanged = 501
    """
    Payload: PropertyChangedContext
    Unlike all the others, this not expected to be used by default.  Any expected use of it will be called out
    specifically.
    """

    systemStatus = 601
    """Payload: SystemStatus"""

    projectChanged = 701
    """
    Payload: ProjectChangedContext
    Sent if the project is set for the first time or if the ProjectInfo root, day, or device properties change.
    """

    projectTrialChanged = 702
    """
    Payload: ProjectTrialChangedContext
    Sent if the project trial is changed (via calculate_next_trial_index or equivalent).  Does not need to be sent
    if it is part of the root changing and a projectChanged event is sent.
    """

    # Behavior
    algorithmPause = 1001
    """Payload: None"""
    algorithmResume = 1002
    """Payload: None"""

    tunnelEnter = 1101
    """
    Payload: None

    This event should be keyed to physical tunnel entry by the animal only.  It should not be posted for internal
    definitions of state such as re-'entering' the tunnel after intertrial analysis.
    """

    tunnelExit = 1102
    """
    Payload: None

    This event should be keyed to physical tunnel exit by the animal only.
    """

    # For all pellet, magnet, gate, and fan events that involve sending a command to hardware, the `context` field of
    # the payload is the uuid/context value returned from the auto-trainer-device command (and received back in the ack).

    ## Hardware actions taken during behavior.
    pelletLoadBegin = 1202
    """Payload: CommandContext"""
    pelletLoadEnd = 1203
    """Payload: CommandContext"""

    pelletSendBegin = 1205
    """Payload: CommandContext"""
    pelletSendEnd = 1206
    """Payload: CommandContext"""

    pelletCoverBegin = 1208
    """Payload: CommandContext"""
    pelletCoverEnd = 1209
    """Payload: CommandContext"""

    pelletReleaseBegin = 1211
    """Payload: CommandContext"""
    pelletReleaseEnd = 1212
    """Payload: CommandContext"""

    pelletHomeBegin = 1214
    """Payload: CommandContext"""
    pelletHomeEnd = 1215
    """Payload: CommandContext"""

    pelletRetractBegin = 1220
    """Payload: CommandContext"""
    pelletRetractEnd = 1221
    """Payload: CommandContext"""

    pelletHomeReset = 1222
    """
    Payload: PelletHomeResetContext
    Home reset that is performed every N cycles to handle small accumulations of drift.
    """

    pelletDriftReset = 1223
    """
    Payload: PelletDriftResetContext
    Home reset that is due to drift compensation being exceeded.
    """

    tunnelGateOpenBegin = 1230
    """Payload: CommandContext"""
    tunnelGateOpenEnd = 1231
    """Payload: CommandContext"""
    tunnelGateCloseBegin = 1232
    """Payload: CommandContext"""
    tunnelGateCloseEnd = 1233
    """Payload: CommandContext"""

    tunnelFanOnBegin = 1235
    """Payload: CommandContext"""
    tunnelFanOnEnd = 1236
    """Payload: CommandContext"""
    tunnelFanOffBegin = 1237
    """Payload: CommandContext"""
    tunnelFanOffEnd = 1238
    """Payload: CommandContext"""

    ## Session, trial, and batch analysis state changes.
    sessionStarted = 1331
    """
    Payload: SessionStartedContext

    "Session Start" is currently defined as the animal entering the tunnel.  It should occur after the
    .tunnelEnter event (though that is subject to change if the definition of a "session" starts so we retain the two
    separate events).
    """

    sessionEnded = 1332
    """
    Payload: SessionEndedContext

    The definition of "Session End" depends on whether batch analysis is enabled (is_analysis_deferred value in session
    start).

    # is_analysis_deferred = True
    If batch analysis is enabled, this must be sent after .batchAnalysisEnded if the analysis trial count > 0.  If
    analysis trial count is 0, it must still be sent (where we would have sent .batchAnalysisStarted if there had been
    at least one trial).

    # is_analysis_deferred = False
    If batch analysis is _not_ enabled this must be sent after two conditions are met:
    - tunnel exit
    - capture and analysis (if analysis is enabled and meets requirements to analyze (i.e., mouse seen)) has completed
    for the last (or only) trial while in the tunnel

    It must be sent even if the capture or analysis trial count is zero to balance .sessionStarted.
    """

    trialStarted = 1301
    """
    Payload: TrialStartedContext

    Current associated with triggered (left/right cameras) video record starting.
    """

    trialCaptureEnded = 1305
    """
    Payload: SessionTrialContext

    Current associated with triggered (left/right cameras) video record stopping.  Generally expected to happen when the
    pellet is no longer seen (initiating a new load->trial) or the trial ends for some other reason such as animal
    exiting the tunnel.
    """
    trialEnded = 1311
    """
    Payload: TrialEndedContext

    Called when a trial is fully processes.  If inference/analysis is not enabled, or if requirements for analysis are
    not meet (e.g., mouse seen), this will effectively come right after trialCaptureEnded.

    If batch analysis is enabled, it will be deferred until analysis is complete during that element.  From an event
    perspective, it would appear that multiple trials can be "open" at one time, which is expected.

    It must be sent for every trial_id where .trialStarted is sent, regardless of trial outcome, to balance the call.

    It must also be sent once and only once for each trial.  For example, it should not be sent when capture ends if
    there will be an attempt at analysis.  It should only be sent once when that analysis attempt completes.

    Although in deferred mode trialEnded is emitted during the batch, it intentionally carries no batch_id; it is
    attributed to its batch via trial_id (that trial's other analysis events carry batch_id).
    """

    batchAnalysisStarted = 1321
    """
    Payload: BatchAnalysisStartedContext

    Only sent if batch analysis is enabled (always if analysis trial count > 0, even if the number of trials is only 1).

    Carries a batch_id (stringified uuid v4) identifying this batch-analysis group.  A session may emit more
    than one batchAnalysisStarted/batchAnalysisEnded bracket; the Started and Ended of one batch share the
    same batch_id, and every analysis-phase event produced by that batch carries it.  sessionEnded follows the
    final batchAnalysisEnded.
    """
    batchAnalysisEnded = 1322
    """
    Payload: BatchAnalysisEndedContext

    Only sent if batch analysis is enabled and batchAnalysisStarted was sent (analysis trial count > 0).  Carries the
    same batch_id as its matching batchAnalysisStarted.
    """

    ## Hardware (load-cell, force) changes during behavior.
    headfixLoadCellEnabledChanged = 1401
    """
    Payload: IsEnabledContext

    This is when and as-seen in the behavior state-machines/algorithm, rather than the low-level change in sensor
    analysis itself.
    """
    headfixLoadCellChangedInIntersession = 1405
    """Payload: IsEnabledContext"""
    headfixLoadCellChangedWrongState = 1406
    """Payload: IsEnabledContext"""
    headfixAutoTare = 1411
    """Payload: None"""

    headFixationForceDetectorChanged = 1421
    """
    Payload: IsEnabledContext
    This is when and as-seen in the behavior state-machines/algorithm, rather than the low-level change in sensor
    analysis itself.
    """

    ## Pose identification during trials.
    trialAnimalSeen = 1501
    """
    Payload: TrialSeenContext
    First time the animal is seen by inference after a trial starts.  (batch_id on this event is DEPRECATED
    and ignored — these fire during capture, before any batch exists; see TrialSeenContext.)
    """
    trialRightHandSeen = 1502
    """
    Payload: TrialSeenContext
    First time the right_hand is seen by inference after a trial starts.  (batch_id on this event is
    DEPRECATED and ignored — see TrialSeenContext.)
    """

    trialPelletSeen = 1503
    """
    Payload: TrialSeenContext
    First time the pellet is seen by inference after a trial starts.  (batch_id on this event is DEPRECATED
    and ignored — see TrialSeenContext.)
    """

    ## Auto-clamp and baseline behavior.
    headfixBaselineChanged = 1601
    """
    Payload: BaselineContext
    This is the "make baseline" button in the UI, not the hardware command to change the magnet.
    """

    autoClampEnabledChanged = 1611  # Was headFixationEnabled
    """Payload: IsEnabledContext"""
    autoClampIntensityChanged = 1612
    """Payload: IntensityContext"""
    autoClampReleaseToneFreqChanged = 1613
    """Payload: FrequencyContext"""
    autoClampReleaseDelayChanged = 1614
    """Payload: DelayContext"""

    autoClampEngaged = 1621
    """
    Payload: IntensityContext
    intensity: magnet intensity used for clamp engagement
    """
    autoClampPreDisengage = 1622
    """
    Payload: IntensityContext
    intensity: magnet intensity used for clamp pre-disengagement
    """
    autoClampPlayReleaseTone = 1623
    """Payload: ReleaseToneContext"""
    autoClampDisengaged = 1624
    """
    Payload: IntensityContext
    intensity: magnet intensity used for full clamp disengagement
    """

    ## Intertrial analysis
    intertrialSegmentationBegin = 1701
    """
    Payload: AnalysisTrialContext
    Carries a nullable batch_id (the producing batch's id in deferred/batch mode; None inline or when
    analysis is disabled).
    """

    intertrialSegmentationEnd = 1702
    """
    Payload: AnalysisTrialContext
    Carries a nullable batch_id (the producing batch's id in deferred/batch mode; None inline or when
    analysis is disabled).
    """

    intertrialSegmentationError = 1703
    """
    Payload: IntertrialErrorContext
    Carries a nullable batch_id (the producing batch's id in deferred/batch mode; None inline or when
    analysis is disabled).
    If sent, is assumed to indicate intertrialSegmentationEnd as well.  intertrialSegmentationEnd does not need to be
    sent separately.
    """

    intertrialSegmentationSave = 1704
    """
    Payload: IntertrialSaveContext
    Carries a nullable batch_id (the producing batch's id in deferred/batch mode; None inline or when
    analysis is disabled).
    """

    intertrialSegmentationSaveError = 1705
    """
    Payload: IntertrialErrorContext
    Carries a nullable batch_id (the producing batch's id in deferred/batch mode; None inline or when
    analysis is disabled).
    If sent, is assumed to indicate intertrialSegmentationSave as well.  intertrialSegmentationSave does not need to be
    sent separately.
    """

    intertrialDetectionBegin = 1711
    """
    Payload: AnalysisTrialContext
    Carries a nullable batch_id (the producing batch's id in deferred/batch mode; None inline or when
    analysis is disabled).
    """

    intertrialDetectionEnd = 1712
    """
    Payload: AnalysisTrialContext
    Carries a nullable batch_id (the producing batch's id in deferred/batch mode; None inline or when
    analysis is disabled).
    """

    intertrialDetectionError = 1713
    """
    Payload: IntertrialErrorContext
    Carries a nullable batch_id (the producing batch's id in deferred/batch mode; None inline or when
    analysis is disabled).
    If sent, is assumed to indicate intertrialDetectionEnd as well.  intertrialDetectionEnd does not need to be
    sent separately.
    """

    intertrialDetectionSave = 1714
    """
    Payload: IntertrialSaveContext
    Carries a nullable batch_id (the producing batch's id in deferred/batch mode; None inline or when
    analysis is disabled).
    """

    intertrialDetectionSaveError = 1715
    """
    Payload: IntertrialErrorContext
    Carries a nullable batch_id (the producing batch's id in deferred/batch mode; None inline or when
    analysis is disabled).
    If sent, is assumed to indicate intertrialDetectionSave as well.  intertrialDetectionSave does not need to be
    sent separately.
    """

    intertrialResponse = 1720
    """
    Payload: IntertrialResponseContext
    Carries a nullable batch_id (the producing batch's id in deferred/batch mode; None inline or when
    analysis is disabled).
    Sent once per analyzed trial, as soon as that trial's detection produces its result — so in
    deferred/batch mode the responses are spread through the batch rather than gathered at its end.
    """

    ## Pellet/reach counts.
    pelletPresentedCountChanged = 1800
    """Payload: CountChangeContext"""

    pelletConsumedCountChanged = 1802
    """Payload: CountChangeContext"""

    reachCountChanged = 1803
    """Payload: CountChangeContext"""

    successfulReachesCountChanged = 1804
    """Payload: CountChangeContext"""

    dayStarted = 1811
    """Payload: DayStartedContext"""

    dayPelletPresentedCountChanged = 1812
    """Payload: CountChangeContext"""

    dayPelletConsumedCountChanged = 1813
    """Payload: CountChangeContext"""

    dayReachCountChanged = 1814
    """Payload: CountChangeContext"""

    daySuccessfulReachesCountChanged = 1815
    """Payload: CountChangeContext"""

    ## Reach analysis.
    trialPelletPresented = 1901
    """
    Payload: SessionTrialContext

    Sent when the pellet is considered "presented" in the definition of how long until the reach occurred, etc.
    """

    trialReachEvents = 1911
    """
    Payload: TrialReachEventsContext
    Carries a nullable batch_id (the producing batch's id in deferred/batch mode; None inline or when
    analysis is disabled).
    Deprecated: superseded by intertrialResponse, whose response_data.reach_events carries the same list
    alongside the hand/other pellet events and the trial's counts. Consumers should read that instead.
    """

    intertrialPelletShift = 1921
    """
    Payload: PelletShiftContext
    Sent for any calculated pellet shift, even if not applied (e.g. during batch processing).  Carries a
    nullable batch_id (the producing batch's id in deferred/batch mode; None inline or when analysis is
    disabled).
    """

    # Device
    # These are independent of higher-level events that may share some content such as pelletLoadBegin.
    deviceCommandSend = 2001
    """Payload: CommandContext"""
    deviceCommandAcknowledge = 2002
    """Payload: CommandContext"""

    # Analysis
    loadCellEngagedChanged = 4001
    """Payload: IsEngagedContext"""
    headbarPressureEngagedChanged = 4011
    """Payload: IsEngagedContext"""

    # Training (application behavior)
    # These events are expected to be provided by applications/scripts that are using the training package.
    trainingModeChanged = 5001
    """Payload: TrainingModeContext"""

    trainingPlanLoad = 5101
    """Payload: TrainingPlanContext"""

    trainingPhaseEnter = 5201
    """Payload: TrainingPhaseContext"""
    trainingPhaseExit = 5202
    """Payload: TrainingPhaseContext"""

    trainingProgressUpdate = 5501
    """Payload: TrainingPhaseContext"""

    # Training (internal behavior)
    # These events are expected to be provided by the autotrainer.training package itself for internal tracking and
    # not by applications or other consumers of the package.
    protocolEvent = 5801
    """Payload: defined by autotrainer.training package"""

    protocolPlanEvent = 5811
    """Payload: defined by autotrainer.training package"""

    protocolPhaseEvent = 5821
    """Payload: defined by autotrainer.training package"""

    protocolPredicateEvent = 5831
    """Payload: defined by autotrainer.training package"""

    protocolActionEvent = 5841
    """Payload: defined by autotrainer.training package"""

    protocolProgressEvent = 5851
    """Payload: defined by autotrainer.training package"""

    # Detector/alarm
    detectorChanged = 6001
    """
    Payload: DetectorStatus

    Sent when either of is_active or is_enabled changes.
    """

    alarmChanged = 6501
    """
    Payload: AlarmStatus

    Sent when either of is_active or is_enabled changes.
    """

    # Animal
    animalCreated = 7001
    """
    Payload: AnimalStatus
    When a new animal is entered in the Subject field/list and saved.
    """
    animalUpdated = 7002
    """
    Payload: AnimalStatus
    Animal json file is updated and saved for any property.
    """
    animalSelected = 7003
    """
    Payload: Optional[AnimalStatus]

    The selected animal's status, or None when the selection is cleared (no animal is selected).
    """

    # Utility
    unknown = 999999
    """Payload: None"""
