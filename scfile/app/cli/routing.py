from pathlib import Path

from scfile.app.enums import AnimateCommand, CliCommand


def resolve(args: list[str]) -> list[str]:
    if not args or args[0].startswith("-") or args[0] in CliCommand:
        return args

    command = _command(tuple(map(Path, args)))
    return [*command, *args]


def _command(paths: tuple[Path, ...]) -> tuple[CliCommand | AnimateCommand, ...]:
    source = paths[0]
    if source.suffix.lower() == ".mdat" or (source.is_dir() and "map_cache" in source.parts):
        return (CliCommand.MAPCACHE,)

    animation = _animation(paths)
    if animation is not None:
        return CliCommand.ANIMATE, animation

    return (CliCommand.CONVERT,)


def _animation(paths: tuple[Path, ...]) -> AnimateCommand | None:
    animations = tuple(path for path in paths if path.suffix.lower() in (".mcal", ".mcvd"))
    models = tuple(path for path in paths if path.suffix.lower() == ".mcsb")
    if len(animations) != 1 or not models:
        return None

    animation = animations[0]

    if animation.suffix.lower() == ".mcal" and len(models) == 1:
        return AnimateCommand.BODY

    if animation.suffix.lower() != ".mcvd":
        return None

    stem = animation.stem.lower()
    weapon_fp = "fp_" in stem or "wpn_" in stem

    if weapon_fp:
        if len(models) == 1:
            return AnimateCommand.ARMS

        if len(models) == 2:
            hands = sum("hands" in model.stem.lower() for model in models)
            if hands == 1:
                return AnimateCommand.ARMS

        return None

    if len(models) == 1:
        return AnimateCommand.FACE

    return None
