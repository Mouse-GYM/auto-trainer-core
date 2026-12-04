import csv
from datetime import datetime
from pathlib import Path

from autotrainer.core.event import AlarmKind, AlarmStatus, EventInfo, EventKind, build_event
from autotrainer.core.event.file_event_plugin import FileEventPlugin


def _write_and_read(project_info, info: EventInfo) -> dict:
    plugin = FileEventPlugin()
    plugin.set_project(project_info)
    plugin.process_event(info, 0)
    plugin.close()
    files = list(Path(project_info.root).rglob("*_events.csv"))
    assert len(files) == 1
    with files[0].open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 1
    return rows[0]


def test_rows_keep_pre_rename_names(project_info):
    row = _write_and_read(project_info, build_event(
        EventKind.alarmChanged, AlarmStatus(alarm_id=AlarmKind.thrashing, is_active=True, is_enabled=True)))

    assert row["EventName"] == "ApiEventKind.alarmChanged"
    assert row["EventId"] == str(int(EventKind.alarmChanged))
    assert row["Data"] == ("{'alarm_id': <ApiAlarmKind.thrashing: 301>, 'is_active': True, 'is_enabled': True, "
                           "'is_auto_resume_enabled': False, 'is_stop_condition': False}")


def test_non_enum_kind_is_written_with_str(project_info):
    info = EventInfo(kind=4242, when=datetime.now(), index=1)  # type: ignore[arg-type]
    row = _write_and_read(project_info, info)

    assert row["EventName"] == "4242"
