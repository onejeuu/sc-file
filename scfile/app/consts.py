import os
from pathlib import Path

from scfile.enums import FileFormat
from scfile.types import Formats


ORGANIZATION: str = "onejeuu"
APPLICATION: str = "scfile"

TITLE: str = "scfile"

ACCENT_COLOR: str = "#ffd666"

DEFAULT_OUTPUT: Path = Path.home() / APPLICATION / "export"

MAX_WORKERS: int = 32
DEFAULT_WORKERS: int = min(MAX_WORKERS, os.cpu_count() or 4)

UPDATE_CHECK_TIMEOUT_SECS: float = 5.0

MODEL_FORMAT_ORDER: Formats = (
    FileFormat.OBJ,
    FileFormat.GLB,
    FileFormat.FBX,
)
