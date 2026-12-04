from datetime import datetime
from typing import Callable

from autotrainer.core.event import (
    DetectorKind,
    DetectorStatus,
    EventInfo,
    EventKind,
    build_event,
)
from autotrainer.core.event import event_payloads as p

# A generic (opt-out) view of the overloaded build_event, for iterating every kind without tripping the
# per-kind overloads; create_event_dict in the tools package uses the same view. ``Callable[...]``
# (ellipsis params) is required: the overloaded symbol is not assignable to a Callable that fixes the
# parameter types, since no overload accepts an arbitrary EventKind.
_generic_build: Callable[..., EventInfo] = build_event


class TestBuildEvent:
    def test_fills_kind_when_and_index(self):
        event = build_event(
            EventKind.trialStarted,
            p.TrialStartedContext(session_id="s1", trial_id=1, reason="pellet"),
        )
        assert event.kind is EventKind.trialStarted
        assert isinstance(event.when, datetime)
        assert isinstance(event.index, int)
        assert isinstance(event, EventInfo)
        assert event.repeat == 0

    def test_mapping_context_stored_as_is(self):
        ctx = p.CountChangeContext(change=1, count=2)
        event = build_event(EventKind.reachCountChanged, ctx)
        assert event.context == ctx

    def test_dataclass_context_is_converted_to_mapping(self):
        status = DetectorStatus(
            detector_id=DetectorKind.frontDoor, is_active=True, is_enabled=True
        )
        event = build_event(EventKind.detectorChanged, status)
        # A dataclass payload is asdict()-ed so the stored context is always a plain mapping.
        assert isinstance(event.context, dict)
        assert event.context == {
            "detector_id": DetectorKind.frontDoor,
            "is_active": True,
            "is_enabled": True,
        }

    def test_none_payload_kind_has_none_context(self):
        event = build_event(EventKind.tunnelEnter)
        assert event.context is None
        assert event.kind is EventKind.tunnelEnter

    def test_index_advances_between_events(self):
        first = build_event(EventKind.tunnelEnter)
        second = build_event(EventKind.tunnelExit)
        assert second.index >= first.index

    def test_every_kind_constructs(self):
        # Drift guard: the runtime impl must handle every EventKind member. (Static overload coverage
        # is a separate, pyright-enforced concern; this complements it.)
        for kind in EventKind:
            event = _generic_build(kind, None)
            assert event.kind is kind
            assert isinstance(event.when, datetime)
            assert isinstance(event.index, int)
            assert event.context is None


class TestBatchId:
    """batch_id on the batch brackets (required, non-null) and on analysis-phase events (nullable).

    build_event stores the context mapping as-is, so asserting the stored ``context`` equals the input dict
    is the direct check. (We compare whole dicts rather than subscript ``context``, which is typed
    ``Optional[Mapping]`` — matching the opt-out style of the other tests in this file.)
    """

    def test_batch_started_carries_batch_id(self):
        ctx = {"session_id": "s1", "batch_id": "b1", "analysis_trial_count": 3}
        assert _generic_build(EventKind.batchAnalysisStarted, ctx).context == ctx

    def test_batch_ended_carries_batch_id_and_analysis_count(self):
        ctx = {"session_id": "s1", "batch_id": "b1", "analysis_trial_count": 3, "failed_trial_count": 1}
        assert _generic_build(EventKind.batchAnalysisEnded, ctx).context == ctx

    def test_analysis_event_carries_batch_id(self):
        # Deferred case: the intertrial save is produced inside a batch and carries its id.
        ctx = {"session_id": "s1", "trial_id": 2, "batch_id": "b1", "location": "/x"}
        assert _generic_build(EventKind.intertrialDetectionSave, ctx).context == ctx

    def test_analysis_event_batch_id_none_inline(self):
        # Inline / analysis-disabled case: same event kind, batch_id present but None.
        ctx = {"session_id": "s1", "trial_id": 2, "batch_id": None}
        assert _generic_build(EventKind.trialAnimalSeen, ctx).context == ctx

    def test_capture_only_event_has_no_batch_id(self):
        # Exact-dict equality proves there is no batch_id key on a capture-only event.
        ctx = {"session_id": "s1", "trial_id": 2}
        assert _generic_build(EventKind.trialCaptureEnded, ctx).context == ctx

    def test_two_batch_linkage(self):
        # Shape guarantee: analysis events attribute to their surrounding bracket by batch_id, and the two
        # brackets have distinct ids. (No reconstruction module in this repo yet — this documents the shape.)
        started1 = {"session_id": "s1", "batch_id": "b1", "analysis_trial_count": 1}
        reach1 = {"session_id": "s1", "trial_id": 1, "batch_id": "b1", "trial_reach_events": []}
        started2 = {"session_id": "s1", "batch_id": "b2", "analysis_trial_count": 1}
        reach2 = {"session_id": "s1", "trial_id": 1, "batch_id": "b2", "trial_reach_events": []}

        assert _generic_build(EventKind.batchAnalysisStarted, started1).context == started1
        assert _generic_build(EventKind.trialReachEvents, reach1).context == reach1
        assert _generic_build(EventKind.batchAnalysisStarted, started2).context == started2
        assert _generic_build(EventKind.trialReachEvents, reach2).context == reach2

        # Each analysis event's batch_id matches its bracket's; the two batches are distinct.
        assert reach1["batch_id"] == started1["batch_id"] == "b1"
        assert reach2["batch_id"] == started2["batch_id"] == "b2"
        assert started1["batch_id"] != started2["batch_id"]

    def test_analysis_event_typed_constructor_deferred(self):
        # Unlike the opt-out cases above, this goes through the overloaded build_event with an
        # AnalysisTrialContext instance, exercising the typed feature this PR adds (the constructor form
        # the module docstrings recommend). A wrong overload payload or a missing batch_id field surfaces
        # under a type checker here rather than passing silently.
        ctx = p.AnalysisTrialContext(session_id="s1", trial_id=2, batch_id="b1")
        assert build_event(EventKind.trialAnimalSeen, ctx).context == ctx

    def test_analysis_event_typed_constructor_inline(self):
        # Same typed path with the nullable batch_id absent-of-batch case (inline / analysis disabled).
        ctx = p.AnalysisTrialContext(session_id="s1", trial_id=2, batch_id=None)
        assert build_event(EventKind.intertrialSegmentationBegin, ctx).context == ctx


class TestIntertrialResponse:
    """The intertrialResponse overload / context, mirroring the reach-events Like+Dict pattern."""

    def _reach(self):
        return p.ReachEventDict(init=0, end=10, max=5, method=p.ReachEventMethodLike.RIGHT_HAND,
                                outcome=p.ReachEventOutcomeLike.EATEN, delay_since_presented=0.1)

    def test_typed_constructor_stores_context(self):
        # Hand-built IntertrialResponseDict with a string-enum ReachEventDict; batch_id present (deferred).
        resp = p.IntertrialResponseDict(
            rh_max_vp_list=[[1.0, 2.0, 3.0], None], reach_events=[self._reach()], other_events=[],
            hand_events=[], food_consumed=1, successful_reaches=1, total_reaches=2)
        ctx = p.IntertrialResponseContext(session_id="s1", trial_id=2, batch_id="b1", response_data=[resp])
        event = build_event(EventKind.intertrialResponse, ctx)
        assert event.kind is EventKind.intertrialResponse
        assert event.context == ctx

    def test_generic_build_with_plain_dict_and_null_batch(self):
        ctx = {"session_id": "s1", "trial_id": 2, "batch_id": None, "response_data": []}
        assert _generic_build(EventKind.intertrialResponse, ctx).context == ctx
