from datetime import datetime

from autotrainer.core import HeadbarPressureMonitor
from autotrainer.core.event import EventInfo, EventKind


def test_engaged_event_keeps_monitor_timing(mock_event_manager):
    monitor = HeadbarPressureMonitor()
    monitor._last_when = 1_700_000_000.5
    monitor._last_index = 77

    monitor.is_engaged = True

    posted = [call.args[0] for call in mock_event_manager.post_event.call_args_list
              if call.args[0].kind == EventKind.headbarPressureEngagedChanged]
    assert len(posted) == 1
    event: EventInfo = posted[0]
    assert event.when == datetime.fromtimestamp(1_700_000_000.5)
    assert event.index == 77
    assert event.context == {"is_engaged": True}
