from collections.abc import Callable, Iterable, Iterator
from concurrent import futures
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from multiprocessing import get_context

from scfile.app.consts import DEFAULT_WORKERS, MAX_WORKERS
from scfile.app.events import TaskError

from .base import CancellationSignal, TaskContext


def parallel[Input, Output](
    items: Iterable[Input | TaskError],
    operation: Callable[[Input], Output],
    context: TaskContext,
    workers: int | None = None,
    *,
    cancelled: CancellationSignal | None = None,
) -> Iterator[Output | TaskError]:
    # Resolve worker count
    max_workers = min(workers if workers is not None else DEFAULT_WORKERS, MAX_WORKERS)
    if max_workers <= 1:
        yield from _synchronous(items, operation, context, cancelled)
        return

    source = iter(items)
    limit = max_workers * 2

    pool: futures.Executor
    if cancelled is None:
        pool = ThreadPoolExecutor(max_workers=max_workers)
    else:
        pool = ProcessPoolExecutor(max_workers=max_workers, mp_context=get_context("spawn"))

    with pool:
        pending: set[futures.Future[Output]] = set()
        exhausted = False
        stopping = False

        while pending or not exhausted:
            while not context.stopped and not exhausted and len(pending) < limit:
                try:
                    item = next(source)

                except StopIteration:
                    exhausted = True
                    break

                if context.stopped:
                    break

                if isinstance(item, TaskError):
                    yield item
                    continue

                pending.add(pool.submit(operation, item))

            if context.stopped and not stopping:
                if cancelled is not None:
                    cancelled.set()
                for future in pending:
                    future.cancel()
                stopping = True

            if not pending:
                break

            done, pending = futures.wait(pending, timeout=0.05, return_when=futures.FIRST_COMPLETED)
            for future in done:
                if not future.cancelled():
                    yield future.result()


def _synchronous[Input, Output](
    items: Iterable[Input | TaskError],
    operation: Callable[[Input], Output],
    context: TaskContext,
    cancelled: CancellationSignal | None = None,
) -> Iterator[Output | TaskError]:
    for item in items:
        if context.stopped:
            if cancelled is not None:
                cancelled.set()
            break

        if isinstance(item, TaskError):
            yield item
            continue

        yield operation(item)
