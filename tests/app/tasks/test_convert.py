from pathlib import Path

from scfile.app.enums import OutputLayout
from scfile.app.events import TaskItem, TaskItemFailure
from scfile.app.tasks import execute
from scfile.app.tasks.convert import ConvertTask, OutputDirectory, OutputTarget
from scfile.enums import FileFormat
from scfile.formats import registry
from scfile.options import Options
from tests.fixtures import ASSETS


def _task(source: Path, output: OutputDirectory) -> ConvertTask:
    return ConvertTask(
        sources=(source,),
        filters=tuple(registry.filters(FileFormat.MIC)),
        options=Options(),
        output=output,
        layout=OutputLayout.DUMP,
        workers=1,
    )


def test_output_directory_with_format_suffix(tmp_path: Path) -> None:
    source = ASSETS / "formats/image/source/screen.mic"
    output = tmp_path / "output.png"
    events = []

    summary = execute(_task(source, OutputDirectory(output)), events.append)

    item = next(event for event in events if isinstance(event, TaskItem))
    assert summary.files.written == 1
    assert item.output is not None
    assert item.output == output / "screen.png"
    assert item.output.is_file()
    assert output.is_dir()



def test_output_target_writes_requested_file(tmp_path: Path) -> None:
    source = ASSETS / "formats/image/source/screen.mic"
    output = tmp_path / "result.png"
    events = []

    summary = execute(
        ConvertTask(
            sources=(source,),
            filters=tuple(registry.filters(FileFormat.MIC)),
            options=Options(),
            output=OutputTarget(output),
            workers=1,
        ),
        events.append,
    )

    item = next(event for event in events if isinstance(event, TaskItem))
    assert summary.files.written == 1
    assert item.output == output
    assert output.is_file()


def test_failed_conversion_does_not_create_output_directory(tmp_path: Path) -> None:
    source = tmp_path / "invalid.mic"
    source.write_bytes(b"invalid")
    output = tmp_path / "output.png"
    events = []

    summary = execute(_task(source, OutputDirectory(output)), events.append)

    assert summary.work.failed == 1
    assert any(isinstance(event, TaskItemFailure) for event in events)
    assert not output.exists()
