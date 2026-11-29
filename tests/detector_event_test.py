from typing import Optional

import pytest

from autotrainer.core.analysis.detector import BaseDetector
from autotrainer.core.event import DetectorKind, EventKind
from autotrainer.core.testing import get_api_event_context


@pytest.fixture(autouse=True)
def _use_mock_event_manager(mock_event_manager):
    pass


class FrontDoorDetector(BaseDetector):
    detector_api_kind = DetectorKind.frontDoor

    def _check_state(self, *, force=False) -> Optional[float]:
        return None


def test_engaging_posts_detector_changed():
    detector = FrontDoorDetector()
    detector.is_engaged = True

    context = get_api_event_context(EventKind.detectorChanged)
    assert context is not None
    assert context["detector_id"] is DetectorKind.frontDoor
    assert context["is_active"] is True
