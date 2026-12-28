import pytest

from autotrainer.core.analysis.animal_evasion_alarm import AnimalEvasionAlarm
from autotrainer.core.analysis.autoclamp_self_disengage_detector import AutoClampSelfDisengageDetector
from autotrainer.core.analysis.sensor_analysis import SensorAnalysis
from autotrainer.core.configuration.autoclamp_evasion_config import AutoClampSelfDisengageDetectorConfig
from autotrainer.core.event import DetectorKind, EventKind
from autotrainer.core.testing import get_api_event_context


@pytest.fixture(autouse=True)
def _use_mock_event_manager(mock_event_manager):
    pass


@pytest.fixture
def detector():
    return AutoClampSelfDisengageDetector()


def break_free(detector):
    detector.on_clamp_engaged(10)
    detector.on_tunnel_exit(20)


ENGAGED = "on_clamp_engaged"
RELEASED = "on_clamp_release_started"
EXITED = "on_tunnel_exit"
FORGET = "forget_clamp_engagements"


@pytest.mark.parametrize("calls, expected_count", [
    pytest.param([(ENGAGED, 10), (EXITED, 20)], 1, id="exit-while-clamped"),
    pytest.param([(ENGAGED, 10), (RELEASED, 20), (EXITED, 30)], 0, id="exit-after-release"),
    pytest.param([(ENGAGED, 10), (RELEASED, 20), (EXITED, 20)], 0, id="exit-at-release"),
    pytest.param([(ENGAGED, 10), (RELEASED, 30), (EXITED, 20)], 1, id="exit-before-release-reported-after"),
    pytest.param([(ENGAGED, 10), (RELEASED, 20), (RELEASED, 40), (EXITED, 30)], 0, id="first-release-start-is-kept"),
    pytest.param([(EXITED, 20)], 0, id="never-engaged"),
    pytest.param([(ENGAGED, 20), (EXITED, 10)], 0, id="exit-before-engagement"),
    pytest.param([(ENGAGED, 10), (EXITED, 20), (EXITED, 30)], 1, id="second-exit-not-counted"),
    pytest.param([(ENGAGED, 10), (RELEASED, 20), (EXITED, 30), (ENGAGED, 40), (EXITED, 50)], 1,
                 id="break-free-on-next-visit"),
    pytest.param([(ENGAGED, 10), (RELEASED, 20.2), (ENGAGED, 21), (EXITED, 20)], 1, id="exit-in-earlier-engagement"),
    pytest.param([(ENGAGED, 10), (RELEASED, 20), (ENGAGED, 22), (EXITED, 21)], 0, id="exit-between-engagements"),
    pytest.param([(ENGAGED, 10), (RELEASED, 20), (ENGAGED, 21), (EXITED, 22)], 1, id="exit-in-latest-engagement"),
    pytest.param([(ENGAGED, 10), (FORGET,), (EXITED, 20)], 0, id="forgotten"),
    pytest.param([(ENGAGED, 10), (RELEASED, 20), (ENGAGED, 21), (FORGET,), (EXITED, 15)], 0,
                 id="all-engagements-forgotten"),
])
def test_break_free_count(detector, calls, expected_count):
    for method, *args in calls:
        getattr(detector, method)(*args)

    assert detector.self_disengage_count == expected_count
    assert detector.is_engaged is (expected_count > 0)


def test_trigger_of_two_engages_on_second_break_free(detector):
    detector.config = AutoClampSelfDisengageDetectorConfig(self_disengage_trigger=2)

    break_free(detector)
    assert detector.self_disengage_count == 1
    assert not detector.is_engaged

    break_free(detector)
    assert detector.self_disengage_count == 2
    assert detector.is_engaged


@pytest.mark.parametrize("in_place", [False, True])
@pytest.mark.parametrize("trigger", [0, -1])
def test_trigger_below_one_behaves_as_one(detector, trigger, in_place):
    if in_place:
        detector.config.self_disengage_trigger = trigger
        detector.update_config()
    else:
        detector.config = AutoClampSelfDisengageDetectorConfig(self_disengage_trigger=trigger)

    assert detector.config.self_disengage_trigger == trigger
    assert not detector.is_engaged

    break_free(detector)
    assert detector.is_engaged

    detector.self_disengage_count = 0
    assert not detector.is_engaged


def test_reset_count_disengages(detector):
    break_free(detector)
    assert detector.is_engaged

    detector.self_disengage_count = 0
    assert not detector.is_engaged


def test_lowering_trigger_reevaluates_state(detector):
    detector.config = AutoClampSelfDisengageDetectorConfig(self_disengage_trigger=3)
    detector.self_disengage_count = 2
    assert not detector.is_engaged

    detector.update_config(AutoClampSelfDisengageDetectorConfig(self_disengage_trigger=2))
    assert detector.is_engaged


def test_still_counts_after_stop(detector):
    detector.stop()

    break_free(detector)
    assert detector.self_disengage_count == 1
    assert detector.is_engaged


def test_engaging_posts_detector_changed(detector):
    break_free(detector)

    context = get_api_event_context(EventKind.detectorChanged)
    assert context is not None
    assert context["detector_id"] is DetectorKind.animalAutoClampSelfDisengage
    assert context["is_active"] is True


@pytest.fixture
def analysis(monkeypatch, request):
    monkeypatch.setattr(AnimalEvasionAlarm, "use_daemon", False)
    sensor_analysis = SensorAnalysis()
    alarm = sensor_analysis.animal_evasion_alarm
    request.addfinalizer(alarm.stop)
    alarm.start()
    return sensor_analysis


def engage_pellet_detector(analysis):
    detector = analysis.autoclamp_evasion_detector
    detector.pellets_consumed = detector.config.pellets_consumed_trigger


def engage_self_disengage_detector(analysis):
    detector = analysis.autoclamp_self_disengage_detector
    detector.self_disengage_count = detector.config.self_disengage_trigger


def test_alarm_sub_detectors(analysis):
    assert analysis.animal_evasion_alarm.sub_detectors == {
        "autoclamp_evasion": analysis.autoclamp_evasion_detector,
        "autoclamp_self_disengage": analysis.autoclamp_self_disengage_detector,
    }


@pytest.mark.parametrize("engage, reason", [
    (engage_pellet_detector, "autoclamp_evasion"),
    (engage_self_disengage_detector, "autoclamp_self_disengage"),
])
def test_either_detector_alone_engages_alarm(analysis, engage, reason):
    alarm = analysis.animal_evasion_alarm
    assert not alarm.is_engaged

    engage(analysis)
    assert alarm.is_engaged
    assert alarm.engaged_reasons == [reason]


@pytest.mark.parametrize("pellets_first", [True, False])
def test_alarm_stays_engaged_until_both_counts_are_reset(analysis, pellets_first):
    alarm = analysis.animal_evasion_alarm
    engage_pellet_detector(analysis)
    engage_self_disengage_detector(analysis)
    assert alarm.engaged_reasons == ["autoclamp_evasion", "autoclamp_self_disengage"]

    resets = [
        (analysis.autoclamp_evasion_detector, "pellets_consumed"),
        (analysis.autoclamp_self_disengage_detector, "self_disengage_count"),
    ]
    if not pellets_first:
        resets.reverse()

    setattr(*resets[0], 0)
    assert alarm.is_engaged

    setattr(*resets[1], 0)
    assert not alarm.is_engaged
    assert alarm.engaged_reasons == []
