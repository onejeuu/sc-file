from scfile.app.enums import CliCommand
from scfile.app.formats import FORMAT_SPECS
from scfile.app.gui.formats import FORMAT_GROUPS


def test_format_groups_use_conversion_specs() -> None:
    assert tuple(FORMAT_SPECS[group.spec] for group in FORMAT_GROUPS) == tuple(
        spec for spec in FORMAT_SPECS.values() if spec.command is CliCommand.CONVERT
    )
