import traceback
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from functools import partial
from itertools import batched
from multiprocessing import get_context
from pathlib import Path
from typing import ClassVar

from scfile import exceptions
from scfile.app.consts import DEFAULT_WORKERS, MAX_WORKERS
from scfile.app.enums import TaskKind
from scfile.app.events import TaskError, TaskEvent, TaskItem, TaskItemFailure, TaskStarted
from scfile.app.mapcache import options_for_path
from scfile.convert import mapcache
from scfile.core import Resources
from scfile.formats.mca import mappings
from scfile.options import Options

from .base import CancellationSignal, Task, TaskContext
from .parallel import parallel


type MapCacheRegion = tuple[mapcache.Region, list[Path]]
type MapCacheResult = TaskItem | TaskItemFailure


def _merge_region(
    region: MapCacheRegion,
    output: Path,
    options: Options,
    cancelled: Callable[[], bool],
    resources: Resources,
) -> MapCacheResult | None:
    key, paths = region
    source = f"({key.x}, {key.z})"

    try:
        filename, chunks = mapcache.merge(key, paths, output, options, cancelled, resources)
        return TaskItem(
            output=output / filename,
            detail=f"Merged {chunks} chunks",
        )

    except exceptions.MergeInterrupted:
        return None

    except exceptions.ScFileException as error:
        return TaskItemFailure(error.location or source, error)

    except OSError as error:
        return TaskItemFailure(str(error.filename or source), error)

    except Exception as error:
        return TaskItemFailure(source, error, traceback.format_exc())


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

        result = _merge_region(region, output, options, cancelled.is_set, resources)
        if result is not None:
            results.append(result)

    return tuple(results)


@dataclass(frozen=True, slots=True)
class MapCacheTask(Task):
    kind: ClassVar[TaskKind] = TaskKind.MAPCACHE

    source: Path
    output: Path | None
    options: Options
    workers: int | None = None

    def run(
        self,
        context: TaskContext,
    ) -> Iterator[TaskEvent]:
        default_output = (
            self.source.parent if self.source.is_file() else self.source.with_name(f"{self.source.name}_mca")
        )
        output = (self.output or default_output).resolve()
        options = options_for_path(self.options, self.source)

        result = mapcache.scan(self.source, context.cancelled.is_set)
        mapping = mapcache.group(result.paths)
        yield TaskStarted(self.kind, len(mapping), output)

        for error in result.errors:
            yield TaskError(error, source=error.filename)

        if context.stopped:
            return

        if not result.paths:
            if not result.errors:
                yield TaskError(exceptions.RegionError("No MDAT files found.", location=str(self.source)))
            return

        if not mapping:
            yield TaskError(exceptions.RegionError("No valid regions found.", location=str(self.source)))
            return

        output.mkdir(parents=True, exist_ok=True)

        regions = tuple(mapping.items())
        requested_workers = self.workers if self.workers is not None else DEFAULT_WORKERS
        workers = min(requested_workers, MAX_WORKERS, len(regions))

        if workers <= 1:
            resources = Resources({mappings.RESOURCE_KEY: mappings.build(options.mca_mappings)})
            operation = partial(
                _merge_region,
                output=output,
                options=options,
                cancelled=context.cancelled.is_set,
                resources=resources,
            )
            for result in parallel(regions, operation, context, workers=workers):
                if result is not None:
                    yield result
            return

        # Reuse mapping resources for two regions while keeping at least one batch per worker.
        batch_size = min(2, len(regions) // workers)
        with get_context("spawn").Manager() as manager:
            cancelled = manager.Event()
            operation = partial(
                _merge_batch,
                output=output,
                options=options,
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
