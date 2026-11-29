from enum import Enum
from typing import Callable


def legacy_enum_repr(legacy_class_name: str) -> Callable[[Enum], str]:
    """``__repr__`` for an enum renamed out of auto-trainer-api that keeps its pre-rename ``Api*`` class name.

    ``FileEventPlugin`` writes ``str(info.context)`` into the event file's Data column, which embeds the ``repr``
    of every enum in the context, and event-file readers parse those rows. Keeping the old name keeps the files
    byte-identical across the rename.
    """

    def __repr__(self: Enum) -> str:
        return f"<{legacy_class_name}.{self.name}: {self.value!r}>"

    return __repr__
