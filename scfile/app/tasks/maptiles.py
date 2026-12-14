from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum
from functools import partial
from pathlib import Path
from typing import Any, ClassVar

from scfile import exceptions
from scfile.app.enums import TaskKind
from scfile.app.events import TaskEvent, TaskItem, TaskStarted
from scfile.convert import maptiles
from scfile.convert.maptiles import Tiles
from scfile.options import Options

from .base import Task, TaskContext


class MapTilesImage(StrEnum):
    JPEG = "JPEG"
    PNG = "PNG"

    @classmethod
    def parse(cls, output: Path) -> "MapTilesImage | None":
        match output.suffix.lower():
            case ".jpg" | ".jpeg":
                return cls.JPEG
            case ".png":
                return cls.PNG

    @property
    def suffix(self) -> str:
        match self:
            case self.JPEG:
                return ".jpg"
            case self.PNG:
                return ".png"

    def save(self, value: int | None = None) -> dict[str, Any]:
        match self:
            case self.JPEG:
                return {"format": self.value, "quality": maptiles.JPEG_QUALITY if value is None else value}
            case self.PNG:
                compression = maptiles.PNG_COMPRESSION if value is None else value
                return {"format": self.value, "compress_level": compression}

    def estimate(self, pixels: int, value: int) -> tuple[int, int]:
        """Estimate encoded byte range from current game maps."""

        match self:
            case self.JPEG:
                scale = (10 / (102 - value)) ** 0.8
                return round(pixels * scale * 0.10), round(pixels * scale * 0.18)
            case self.PNG:
                if value == 0:
                    size = pixels * 3
                    return size, size
                scale = 0.63 + (0.46 / value**1.5)
                return round(pixels * scale * 0.73), round(pixels * scale * 1.45)


@dataclass(frozen=True, slots=True)
class MapTilesTask(Task):
    kind: ClassVar[TaskKind] = TaskKind.MAPTILES

    tiles: Tiles
    output: Path
    options: Options
    save: maptiles.SaveOptions
    scale: int = 100

    def run(self, context: TaskContext) -> Iterator[TaskEvent]:
        yield TaskStarted(self.kind, len(self.tiles) + 1, self.output)

        try:
            result = maptiles.render(
                self.tiles,
                self.output,
                options=self.options,
                save=self.save,
                scale=self.scale,
                cancelled=context.cancelled.is_set,
                progress=lambda path: context.advance(str(path), "Assembled"),
                encoding=partial(context.status, "Encoding"),
            )

        except exceptions.MergeInterrupted:
            return

        yield TaskItem(output=result.output, detail=f"Assembled {result.tiles} tiles")
