import traceback
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from functools import partial
from itertools import batched
from multiprocessing import get_context
from pathlib import Path
from typing import ClassVar

from scfile import exceptions, formats
from scfile.app import files
from scfile.app.consts import DEFAULT_WORKERS, MAX_WORKERS
from scfile.app.enums import TaskKind
from scfile.app.events import TaskError, TaskEvent, TaskItem, TaskItemFailure, TaskStarted
from scfile.convert import mapcache
from scfile.core import Resources
from scfile.formats.mca import mappings
from scfile.options import Options

from .base import CancellationSignal, Task, TaskContext
from .parallel import parallel


type MapCacheRegion = tuple[mapcache.Region, list[Path]]
type MapCacheResult = TaskItem | TaskItemFailure | TaskError


def _merge_region(
    region: MapCacheRegion,
    output: Path,
    options: Options,
    cancelled: Callable[[], bool],
    resources: Resources,
) -> tuple[MapCacheResult, ...]:
    key, paths = region
    source = f"({key.x}, {key.z})"

    try:
        result = mapcache.merge(key, paths, output, options, cancelled, resources)

    except exceptions.MergeInterrupted:
        return ()

    except Exception as error:
        return (TaskItemFailure(source, error, traceback.format_exc()),)

    events: list[MapCacheResult] = [TaskError(failure.error, source=str(failure.path)) for failure in result.errors]
    if result.filename is not None:
        events.append(TaskItem(output=output / result.filename, detail=f"Merged {result.chunks} chunks"))

    return tuple(events)


def _merge_batch(
    regions: tuple[MapCacheRegion, ...],
    output: Path,
    options: Options,
    cancelled: CancellationSignal,
) -> tuple[MapCacheResult, ...]:
    if cancelled.is_set():
        return ()

    resources = Resources({mappings.RESOURCE_KEY: mappings.build(options.mca_mappings)})
    results: list[MapCacheResult] = []
    for region in regions:
        if cancelled.is_set():
            break

        results.extend(_merge_region(region, output, options, cancelled.is_set, resources))

    return tuple(results)


@dataclass(frozen=True, slots=True)
class MapCacheTask(Task):
    kind: ClassVar[TaskKind] = TaskKind.MAPCACHE

    sources: tuple[Path, ...] | Path
    output: Path
    options: Options
    workers: int | None = None

    def run(
        self,
        context: TaskContext,
    ) -> Iterator[TaskEvent]:
        sources = (self.sources,) if isinstance(self.sources, Path) else self.sources
        output = self.output.resolve()
        paths: list[Path] = []
        errors: list[TaskError] = []
        for item in files.scan(
            sources,
            filters=(formats.MdatDecoder.suffix(),),
            cancelled=context.cancelled.is_set,
        ):
            if context.stopped:
                break

            if isinstance(item, TaskError):
                errors.append(item)
                continue

            path = Path(item.path)
            try:
                if mapcache.is_fragment(path):
                    paths.append(path)

            except OSError as error:
                errors.append(TaskError(error, source=item.path))

        mapping = mapcache.group(sorted(paths))
        yield TaskStarted(self.kind, len(mapping), output)
        yield from errors

        if context.stopped:
            return

        if not mapping:
            if paths or not errors:
                message = "No valid regions found." if paths else "No MDAT files found."
                location = str(sources[0]) if len(sources) == 1 else None
                yield TaskError(exceptions.RegionError(message, location=location))
            return

        output.mkdir(parents=True, exist_ok=True)

        regions = tuple(mapping.items())
        requested_workers = self.workers if self.workers is not None else DEFAULT_WORKERS
        workers = min(requested_workers, MAX_WORKERS, len(regions))

        if workers <= 1:
            resources = Resources({mappings.RESOURCE_KEY: mappings.build(self.options.mca_mappings)})

            for region in regions:
                if context.stopped:
                    break
                yield from _merge_region(region, output, self.options, context.cancelled.is_set, resources)
            return

        # Reuse mapping resources for two regions while keeping at least one batch per worker.
        batch_size = min(2, len(regions) // workers)
        with get_context("spawn").Manager() as manager:
            cancelled = manager.Event()
            operation = partial(
                _merge_batch,
                output=output,
                options=self.options,
                cancelled=cancelled,
            )

            results = parallel(
                batched(regions, batch_size),
                operation,
                context,
                workers=workers,
                cancelled=cancelled,
            )

            for result in results:
                if isinstance(result, TaskError):
                    yield result
                else:
                    yield from result
