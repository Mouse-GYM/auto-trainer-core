from dataclasses import dataclass
from datetime import datetime
from typing import Any, Mapping, Optional

from typing_extensions import Self

from .event_kind import EventKind


@dataclass(frozen=True)
class EventInfo:
    """
    EventInfo is a structured definition for "events" in the system.  The primary goal is to provide a history of
    actions and changes that are consequential to animal training in a structured format that can be parsed in
    conjunction with outer data files.  This is generally a subset of the information that is needed or useful for
    general logging.
    """
    kind: EventKind
    """
    The kind of event, an `EventKind` member.
    """
    when: datetime
    """
    The time the event occurred.  This is typically presented as a date/time string in the output.
    """
    index: int
    """
    An time-based index that may be more precise than standard date-time functions.  Typically set via 
    `time.perf_counter_ns()`.  The same method of indexing must be used across all `EventInfo` providers if indexing 
    is expected to be consistent across all event types.
    """
    context: Optional[Mapping[str, Any]] = None
    """
    An optional object containing event specific information.  `EventInfo` collections are typically presented in a
    structured, row-column format.  Complex hierarchical data structures may not be represented well in this format.  
    The object must be serializable to JSON using the default JSON encoder and be pickleable to ensure support in all
    event manager sinks.
    """

    repeat: int = 0
    """
    The number of _additional_ times this event has occurred.  A value of N > 0 indicates it is a repeat of the
    previously last event, and has happened N times since then.  The `when` and `index` fields represent the time 
    of the final repeat event.
    """

    def is_same(self, info: Self) -> bool:
        """
        Provide a deeper than ReferenceEquals comparison of two `EventInfo` objects to determine repeat events.  It is
        less stringent than a raw shallow compare as fields like when and index are expected to be different for repeat
        events.  There may be specialized `EventInfo` instances require a custom comparison of `context` to determine
        sameness in which case this can be overridden in a subclass.

        There may still be a reason to know if two references are to the actual same object instance, so have chosen not
        to overriding `__eq__` for this specialized version of "do these represent the same event as a different time".

        Args:
            info: another `EventInfo` object to compare against.

        Returns:
            True if the two `EventInfo` objects are the same, False otherwise.
        """
        return info is not None and self.kind == info.kind and self.context == info.context
