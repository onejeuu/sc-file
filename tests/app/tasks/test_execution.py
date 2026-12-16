from collections.abc import Iterator
from pathlib import Path
from typing import ClassVar

from scfile import exceptions
from scfile.app import files
from scfile.app.enums import OutputLayout, TaskKind, TaskOutcome
from scfile.app.events import TaskError, TaskEvent, TaskItem, TaskItemFailure, TaskStarted, TaskSummary
from scfile.app.tasks import Task, TaskContext, execute
from scfile.app.tasks.convert import ConvertTask, OutputDirectory, _hashed
from scfile.enums import OnConflict
from scfile.formats import registry
from scfile.options import Options
from tests.fixtures import ASSETS


ALL_FORMATS = tuple(registry.filters())


class SampleTask(Task):
    kind: ClassVar[TaskKind] = TaskKind.CONVERT

    def run(self, context: TaskContext) -> Iterator[TaskEvent]:
        output = Path("output")
        yield TaskStarted(self.kind, 3, output)
        yield TaskItem("written", output / "written.obj")
        yield TaskItem("skipped")
        yield TaskItemFailure("broken", ValueError("broken"))


class BrokenTask(Task):
    kind: ClassVar[TaskKind] = TaskKind.ANIMATE

    def run(self, context: TaskContext) -> Iterator[TaskEvent]:
        yield TaskStarted(self.kind, 1)
        raise RuntimeError("broken")


def test_execute() -> None:
    events: list[TaskEvent] = []

    summary = execute(SampleTask(), events.append)

    assert isinstance(events[0], TaskStarted)
    assert summary.total == 3
    assert summary.work.completed == 3
    assert summary.work.failed == 1
    assert summary.files.written == 1
    assert summary.files.skipped == 1
    assert summary.output == Path("output")
    assert summary.outcome is TaskOutcome.PARTIAL


def test_execute_error() -> None:
    events: list[TaskEvent] = []

    summary = execute(BrokenTask(), events.append)

    assert isinstance(events[-1], TaskError)
    assert summary.work.completed == 0
    assert summary.work.failed == 1
    assert summary.outcome is TaskOutcome.FAILED


def test_context() -> None:
    context = TaskContext()
    context.stop()

    assert context.stopped


def test_cancelled_context() -> None:
    context = TaskContext()
    context.stop()

    summary = execute(SampleTask(), context=context)

    assert summary.cancelled


def test_unknown_event() -> None:
    summary = TaskSummary(TaskKind.CONVERT)
    summary.add(object())  # type: ignore[arg-type]

    assert summary.outcome is TaskOutcome.EMPTY


def test_convert(tmp_path: Path) -> None:
    source = ASSETS / "formats/document/source/document.nbt"
    events: list[TaskEvent] = []
    task = ConvertTask((source,), ALL_FORMATS, Options(), output=OutputDirectory(tmp_path), workers=1)

    summary = execute(task, events.append)

    assert task.layout is OutputLayout.ROOTED
    assert isinstance(events[0], TaskStarted)
    assert events[0].total == 1
    assert summary.work.completed == 1
    assert summary.files.written == 1
    assert (tmp_path / "document.json").exists()


def test_convert_nonstandalone(tmp_path: Path) -> None:
    root = ASSETS / "formats"
    sources = (root / "models/source/library.mcal",)
    options = Options()
    options.output_formats = {}
    events: list[TaskEvent] = []
    task = ConvertTask(sources, ALL_FORMATS, options, output=OutputDirectory(tmp_path), workers=2)

    summary = execute(task, events.append)

    assert summary.work.completed == 1
    assert summary.work.failed == 0
    assert summary.files.skipped == 1
    assert summary.files.written == 0
    assert len([event for event in events if isinstance(event, TaskItem) and event.detail]) == 1
    assert not list(tmp_path.iterdir())


def test_convert_missing(tmp_path: Path) -> None:
    events: list[TaskEvent] = []
    task = ConvertTask((tmp_path / "missing",), ALL_FORMATS, Options(), workers=2)

    summary = execute(task, events.append)

    assert isinstance(events[0], TaskStarted)
    assert events[0].total == 0
    assert isinstance(events[1], TaskError)
    assert events[1].source == str((tmp_path / "missing").resolve())
    assert summary.work.failed == 1
    assert summary.outcome is TaskOutcome.FAILED


def test_convert_total(tmp_path: Path) -> None:
    task = ConvertTask((tmp_path / "missing",), ALL_FORMATS, Options(), total=7, workers=1)

    events = list(task.run(TaskContext()))

    assert isinstance(events[0], TaskStarted)
    assert events[0].total == 7


def test_convert_errors(tmp_path: Path, monkeypatch) -> None:
    entry = files.FileEntry(str(tmp_path), str(tmp_path / "source"))
    task = ConvertTask((), ALL_FORMATS, Options())
    monkeypatch.setattr(
        "scfile.app.tasks.convert.convert.auto", lambda *args: (_ for _ in ()).throw(exceptions.ConversionError("bad"))
    )
    failure = task._convert((entry, tmp_path / "output"))
    assert isinstance(failure, TaskItemFailure)
    assert failure.traceback is None

    monkeypatch.setattr("scfile.app.tasks.convert.convert.auto", lambda *args: (_ for _ in ()).throw(RuntimeError()))
    failure = task._convert((entry, tmp_path / "output"))
    assert isinstance(failure, TaskItemFailure)
    assert failure.traceback is not None


def test_relative_layout(tmp_path: Path) -> None:
    source = ASSETS / "formats/document/source/document.nbt"
    root = tmp_path / "assets"
    nested = root / "documents"
    nested.mkdir(parents=True)
    document = nested / source.name
    document.write_bytes(source.read_bytes())

    task = ConvertTask(
        (root,), ALL_FORMATS, Options(), output=OutputDirectory(tmp_path / "output"), layout=OutputLayout.RELATIVE, workers=1
    )
    execute(task)

    assert (tmp_path / "output/documents/document.json").exists()


def test_rooted_layout(tmp_path: Path) -> None:
    source = ASSETS / "formats/document/source/document.nbt"
    root = tmp_path / "assets"
    nested = root / "documents"
    nested.mkdir(parents=True)
    document = nested / source.name
    document.write_bytes(source.read_bytes())

    task = ConvertTask(
        (root,), ALL_FORMATS, Options(), output=OutputDirectory(tmp_path / "output"), layout=OutputLayout.ROOTED, workers=1
    )
    execute(task)

    assert (tmp_path / "output/assets/documents/document.json").exists()


def test_dump_replace(tmp_path: Path) -> None:
    source = ASSETS / "formats/document/source/document.nbt"
    left = tmp_path / "left"
    right = tmp_path / "right"
    left.mkdir()
    right.mkdir()
    (left / source.name).write_bytes(source.read_bytes())
    (right / source.name).write_bytes(source.read_bytes())
    output = tmp_path / "output"

    task = ConvertTask((left, right), ALL_FORMATS, Options(), output=OutputDirectory(output), layout=OutputLayout.DUMP, workers=2)
    summary = execute(task)

    clean = output / "document.json"
    hashed = _hashed(clean, str(right / source.name))
    assert summary.files.written == 2
    assert clean.exists()
    assert hashed.exists()

    stale = _hashed(clean, str(left / source.name))
    stale.write_bytes(b"stale")
    execute(task)

    assert not stale.exists()
    assert clean.exists()
    assert hashed.exists()


def test_dump_rename(tmp_path: Path) -> None:
    source = ASSETS / "formats/document/source/document.nbt"
    left = tmp_path / "left"
    right = tmp_path / "right"
    left.mkdir()
    right.mkdir()
    (left / source.name).write_bytes(source.read_bytes())
    (right / source.name).write_bytes(source.read_bytes())
    output = tmp_path / "output"

    task = ConvertTask(
        (left, right),
        ALL_FORMATS,
        Options(on_conflict=OnConflict.RENAME),
        output=OutputDirectory(output),
        layout=OutputLayout.DUMP,
        workers=2,
    )
    summary = execute(task)

    assert summary.files.written == 2
    assert (output / "document.json").exists()
    assert (output / "document (1).json").exists()


def test_dump_skip(tmp_path: Path) -> None:
    source = ASSETS / "formats/document/source/document.nbt"
    left = tmp_path / "left"
    right = tmp_path / "right"
    left.mkdir()
    right.mkdir()
    (left / source.name).write_bytes(source.read_bytes())
    (right / source.name).write_bytes(source.read_bytes())
    output = tmp_path / "output"

    task = ConvertTask(
        (left, right),
        ALL_FORMATS,
        Options(on_conflict=OnConflict.SKIP),
        output=OutputDirectory(output),
        layout=OutputLayout.DUMP,
        workers=2,
    )
    summary = execute(task)

    assert summary.files.written == 1
    assert summary.files.skipped == 1
    assert (output / "document.json").exists()


def test_relative_replace(tmp_path: Path) -> None:
    source = ASSETS / "formats/document/source/document.nbt"
    left = tmp_path / "left"
    right = tmp_path / "right"
    nested = Path("documents") / source.name
    (left / nested).parent.mkdir(parents=True)
    (right / nested).parent.mkdir(parents=True)
    (left / nested).write_bytes(source.read_bytes())
    (right / nested).write_bytes(source.read_bytes())
    output = tmp_path / "output"

    task = ConvertTask(
        (left, right),
        ALL_FORMATS,
        Options(),
        output=OutputDirectory(output),
        layout=OutputLayout.RELATIVE,
        workers=2,
    )
    summary = execute(task)

    clean = output / nested.with_suffix(".json")
    assert summary.files.written == 2
    assert clean.exists()
    assert len(list(clean.parent.glob("document~*.json"))) == 1
