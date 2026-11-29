import pytest

import autotrainer.core.event
import autotrainer.core.event.api_event_kind
from autotrainer.core.event import (AlarmKind, AppTrainingMode, ApplicationMode, DetectorKind, EmergencyResumeReason,
                                    EmergencyStopReason, EventKind, PelletShiftSource)

_PINNED = [
    (EventKind, "ApiEventKind"),
    (PelletShiftSource, "ApiPelletShiftSource"),
    (AlarmKind, "ApiAlarmKind"),
    (DetectorKind, "ApiDetectorKind"),
    (ApplicationMode, "ApiApplicationMode"),
    (AppTrainingMode, "ApiTrainingMode"),
    (EmergencyStopReason, "ApiEmergencyStopReason"),
    (EmergencyResumeReason, "ApiEmergencyResumeReason"),
]


@pytest.mark.parametrize("enum_cls,legacy", _PINNED, ids=[legacy for _, legacy in _PINNED])
def test_repr_keeps_pre_rename_class_name(enum_cls, legacy):
    for member in enum_cls:
        assert repr(member) == f"<{legacy}.{member.name}: {member.value}>"


def test_context_text_matches_pre_rename_event_files():
    assert str({"alarm_id": AlarmKind.thrashing}) == "{'alarm_id': <ApiAlarmKind.thrashing: 301>}"


def test_core_aliases_are_the_renamed_type():
    assert autotrainer.core.event.ApiEventKind is EventKind
    assert autotrainer.core.event.api_event_kind.ApiEventKind is EventKind
