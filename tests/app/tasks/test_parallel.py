from collections.abc import Iterator
from functools import partial
from multiprocessing import get_context
from threading import Event, Thread
from time import sleep
from typing import Protocol

from scfile.app.events import TaskError
from scfile.app.tasks import TaskContext
from scfile.app.tasks.base import CancellationSignal
from scfile.app.tasks.parallel import parallel


class _StartedQueue(Protocol):
    def put(self, value: int) -> None: ...


def _wait_for_cancel(
    value: int,
    cancelled: CancellationSignal,
    started: _StartedQueue,
) -> int:
    started.put(value)
    while not cancelled.is_set():
        sleep(0.01)
    return value


def test_synchronous() -> None:
    error = TaskError(ValueError("broken"))
    calls: list[int] = []

    def operation(value: int) -> int:
        calls.append(value)
        return value * 2

    result = list(parallel([1, error, 2], operation, TaskContext(), workers=1))

    assert result == [2, error, 4]
    assert calls == [1, 2]


def test_synchronous_stop() -> None:
    context = TaskContext()

    def operation(value: int) -> int:
        context.stop()
        return value

    assert list(parallel(range(3), operation, context, workers=1)) == [0]


def test_parallel() -> None:
    result = list(parallel(range(8), lambda value: value * 2, TaskContext(), workers=2))

    assert len(result) == 8
    assert {value for value in result if isinstance(value, int)} == set(range(0, 16, 2))


def test_error() -> None:
    error = TaskError(ValueError("broken"))
    calls: list[int] = []

    def operation(value: int) -> int:
        calls.append(value)
        return value

    result = iter(parallel([error, 1], operation, TaskContext(), workers=2))

    assert next(result) is error
    assert calls == []
    assert list(result) == [1]


def test_parallel_stop() -> None:
    context = TaskContext()
    filled = Event()
    release = Event()
    consumed: list[int] = []
    result: list[int | TaskError] = []

    def items() -> Iterator[int]:
        for value in range(8):
            consumed.append(value)
            if len(consumed) == 4:
                filled.set()
            yield value

    def operation(value: int) -> int:
        release.wait()
        return value

    thread = Thread(target=result.extend, args=(parallel(items(), operation, context, workers=2),))
    thread.start()

    try:
        assert filled.wait(timeout=1)
        context.stop()
        sleep(0.1)
    finally:
        context.stop()
        release.set()
        thread.join(timeout=1)

    assert not thread.is_alive()
    assert consumed == [0, 1, 2, 3]
    assert set(result) == {0, 1}


def test_parallel_stopped() -> None:
    context = TaskContext()
    context.stop()

    assert not list(parallel([1], lambda value: value, context, workers=2))


def test_process_stop() -> None:
    context = TaskContext()
    filled = Event()
    consumed: list[int] = []
    result: list[int | TaskError] = []

    def items() -> Iterator[int]:
        for value in range(8):
            consumed.append(value)
            if len(consumed) == 4:
                filled.set()
            yield value

    with get_context("spawn").Manager() as manager:
        cancelled = manager.Event()
        started = manager.Queue()
        operation = partial(_wait_for_cancel, cancelled=cancelled, started=started)
        work = parallel(
            items(),
            operation,
            context,
            workers=2,
            cancelled=cancelled,
        )
        thread = Thread(target=result.extend, args=(work,))
        thread.start()

        try:
            assert filled.wait(timeout=10)
            started_values = {started.get(timeout=10), started.get(timeout=10)}
        finally:
            context.stop()
            thread.join(timeout=10)

        assert not thread.is_alive()

    assert consumed == [0, 1, 2, 3]
    assert started_values <= set(result)
