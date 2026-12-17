from pathlib import Path
from shutil import copyfile
from threading import Event

from scfile import exceptions
from scfile.app import files
from scfile.app.events import TaskError, TaskEvent, TaskItem, TaskItemFailure, TaskStarted
from scfile.app.tasks import TaskContext, execute
from scfile.app.tasks.mapcache import MapCacheTask, _merge_batch, _merge_region
from scfile.convert import mapcache
from scfile.core import Resources
from scfile.options import Options
from tests.fixtures import ASSETS


def test_missing(tmp_path: Path) -> None:
    events = []

    summary = execute(MapCacheTask((tmp_path / "missing",), tmp_path / "out", Options()), events.append)

    error = events[1]
    assert isinstance(error, TaskError)
    assert isinstance(error.error, FileNotFoundError)
    assert error.traceback is None
    assert summary.work.failed == 1


def test_empty(tmp_path: Path) -> None:
    events = []

    execute(MapCacheTask((tmp_path,), tmp_path / "out", Options()), events.append)

    assert isinstance(events[1], TaskError)
    assert isinstance(events[1].error, exceptions.RegionError)


def test_invalid(tmp_path: Path) -> None:
    (tmp_path / "invalid.mdat").write_bytes(b"data")
    events = []

    execute(MapCacheTask((tmp_path,), tmp_path / "out", Options()), events.append)

    assert isinstance(events[1], TaskError)
    assert isinstance(events[1].error, exceptions.RegionError)


def test_merge_error(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "reg.0.0.mdat"
    source.write_bytes(b"data")
    monkeypatch.setattr(
        "scfile.app.tasks.mapcache.mapcache.merge",
        lambda *args, **kwargs: (_ for _ in ()).throw(OSError(5, "denied", str(source))),
    )
    events = []

    summary = execute(MapCacheTask((tmp_path,), tmp_path / "out", Options()), events.append)

    assert isinstance(events[1], TaskItemFailure)
    assert isinstance(events[1].error, OSError)
    assert summary.work.failed == 1


def test_merge_errors(tmp_path: Path, monkeypatch) -> None:
    region = (mapcache.Region(0, 0), [tmp_path / "reg.0.0.mdat"])
    context = TaskContext()
    resources = Resources()

    def merge_region():
        return _merge_region(region, tmp_path, Options(), context.cancelled.is_set, resources)

    monkeypatch.setattr(
        "scfile.app.tasks.mapcache.mapcache.merge",
        lambda *args, **kwargs: (_ for _ in ()).throw(exceptions.MergeInterrupted()),
    )
    assert merge_region() == ()

    expected = exceptions.RegionError("broken", location="source")
    monkeypatch.setattr(
        "scfile.app.tasks.mapcache.mapcache.merge",
        lambda *args, **kwargs: (_ for _ in ()).throw(expected),
    )
    (failure,) = merge_region()
    assert isinstance(failure, TaskItemFailure)
    assert failure.source == "(0, 0)"

    monkeypatch.setattr(
        "scfile.app.tasks.mapcache.mapcache.merge",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError()),
    )
    (failure,) = merge_region()
    assert isinstance(failure, TaskItemFailure)
    assert failure.traceback is not None


def test_merge_result(tmp_path: Path, monkeypatch) -> None:
    output = tmp_path / "output"
    region = (mapcache.Region(-8, 6), [tmp_path / "r.-8.6.mdat"])
    filename = "r.-8.6.mca"
    monkeypatch.setattr(mapcache, "merge", lambda *args, **kwargs: mapcache.MergeResult(filename, 1024, ()))

    (result,) = _merge_region(region, output, Options(), lambda: False, Resources())

    assert isinstance(result, TaskItem)
    assert result.source is None
    assert result.output == output / filename


def test_merge_batch_stops_after_cancellation(tmp_path: Path, monkeypatch) -> None:
    cancelled = Event()
    regions = tuple((mapcache.Region(index, 0), [tmp_path / f"r.{index}.0.mdat"]) for index in range(3))
    processed: list[mapcache.Region] = []

    def merge(key: mapcache.Region, *args: object, **kwargs: object) -> mapcache.MergeResult:
        processed.append(key)
        cancelled.set()
        return mapcache.MergeResult(f"r.{key.x}.{key.z}.mca", 1, ())

    monkeypatch.setattr(mapcache, "merge", merge)

    result = _merge_batch(regions, tmp_path, Options(), cancelled)

    assert len(result) == 1
    assert processed == [regions[0][0]]


def test_scan_error(tmp_path: Path, monkeypatch) -> None:
    error = OSError(13, "denied", str(tmp_path))
    monkeypatch.setattr(files, "scan", lambda *args, **kwargs: iter([TaskError(error, source=str(tmp_path))]))

    events = list(MapCacheTask((tmp_path,), tmp_path / "out", Options()).run(TaskContext()))

    assert isinstance(events[1], TaskError)
    assert events[1].source == str(tmp_path)


def test_cancel_during_scan(tmp_path: Path, monkeypatch) -> None:
    context = TaskContext()

    def scan(*args, **kwargs):
        context.stop()
        return iter(())

    monkeypatch.setattr(files, "scan", scan)

    events = list(MapCacheTask((tmp_path,), tmp_path / "out", Options()).run(context))

    assert len(events) == 1
    assert isinstance(events[0], TaskStarted)


def test_parallel_merge(tmp_path: Path) -> None:
    source = ASSETS / "formats/region/source/r.0.0.mdat"
    copyfile(source, tmp_path / "reg.0.0.mdat")
    copyfile(source, tmp_path / "reg.1.0.mdat")
    output = tmp_path / "output"

    events = []
    summary = execute(
        MapCacheTask((tmp_path,), output, Options(mdat_version=5), workers=2),
        events.append,
    )

    items = [event for event in events if isinstance(event, TaskItem)]
    assert len(items) == 2
    assert {item.output for item in items} == {output / "r.0.0.mca", output / "r.1.0.mca"}
    assert all(item.output is not None and item.output.is_file() for item in items)
    assert summary.files.written == 2


def test_mixed_sources_keep_valid_fragments(tmp_path: Path) -> None:
    fixture = ASSETS / "formats/region/source/r.0.0.mdat"
    directory = tmp_path / "cache"
    directory.mkdir()
    valid = tmp_path / "reg.0.0.mdat"
    invalid = directory / valid.name
    invalid.write_bytes(b"invalid")
    copyfile(fixture, valid)
    copyfile(fixture, directory / "reg.1.0.mdat")
    ignored = tmp_path / "reg.2.0.txt"
    copyfile(fixture, ignored)
    output = tmp_path / "output"
    events = []

    summary = execute(
        MapCacheTask((directory, valid, ignored), output, Options(mdat_version=5), workers=2),
        events.append,
    )

    assert {path.name for path in output.glob("*.mca")} == {"r.0.0.mca", "r.1.0.mca"}
    assert summary.files.written == 2
    assert summary.work.failed == 1
    assert [event.source for event in events if isinstance(event, TaskError)] == [str(invalid)]


def test_parallel_merge_cancel_accounts_written_regions(tmp_path: Path) -> None:
    source = ASSETS / "formats/region/source/r.0.0.mdat"
    for region in range(8):
        copyfile(source, tmp_path / f"reg.{region}.0.mdat")

    output = tmp_path / "output"
    context = TaskContext()
    events: list[TaskEvent] = []

    def report(event: TaskEvent) -> None:
        events.append(event)
        if isinstance(event, TaskItem):
            context.stop()

    summary = execute(
        MapCacheTask((tmp_path,), output, Options(mdat_version=5), workers=2),
        report,
        context,
    )

    items = [event for event in events if isinstance(event, TaskItem)]
    outputs = {item.output for item in items if item.output is not None}
    written = set(output.glob("*.mca"))

    assert summary.cancelled
    assert summary.work.failed == 0
    assert summary.work.completed == summary.files.written == len(written)
    assert outputs == written


def test_parallel_merge_errors(tmp_path: Path) -> None:
    for region in range(2):
        (tmp_path / f"reg.{region}.0.mdat").write_bytes(b"invalid")

    events = []
    summary = execute(MapCacheTask((tmp_path,), tmp_path / "out", Options(), workers=2), events.append)

    failures = [event for event in events if isinstance(event, TaskError)]
    assert len(failures) == 2
    assert all(isinstance(failure.error, exceptions.ScFileException) for failure in failures)
    assert summary.work.failed == 2
