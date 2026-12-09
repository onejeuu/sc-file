import json
from pathlib import Path

import pytest

from scfile.app import updates
from scfile.app.enums import UpdateStatus
from scfile.app.version import Version


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("v6.1.2", Version(6, 1, 2)),
        ("6.1.2-dev", Version(6, 1, 2, "dev")),
        ("broken", None),
    ],
)
def test_version_parse(value: str, expected: Version | None) -> None:
    assert Version.parse(value) == expected


def test_version() -> None:
    dev = Version(6, 0, 0, "dev")
    release = Version(6, 0, 0)

    assert dev.is_dev
    assert dev.tag == "v6.0-dev"
    assert release.tag == "v6.0.0"
    assert dev < release
    assert dev != object()
    assert release.emoji


def test_current(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    commit = tmp_path / "commit"
    commit.write_text("abc123\n")
    monkeypatch.setattr(updates.files, "resource", lambda _: commit)

    assert updates.current() == "abc123"


def test_current_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(updates.files, "resource", lambda _: (_ for _ in ()).throw(OSError()))

    assert updates.current() is None


@pytest.mark.parametrize(
    ("semver", "payload", "status"),
    [
        ("6.0.0", {"tag_name": "v6.1.0"}, UpdateStatus.AVAILABLE),
        ("6.0.0", {"tag_name": "v6.0.0"}, UpdateStatus.UPTODATE),
        ("6.0.0", {"tag_name": "broken"}, UpdateStatus.ERROR),
        ("broken", {}, UpdateStatus.ERROR),
    ],
)
def test_release(
    semver: str,
    payload: dict[str, str],
    status: UpdateStatus,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(updates, "_fetch", lambda _: payload)

    assert updates.check(semver).status is status


def test_release_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(updates, "_fetch", lambda _: None)

    assert updates.check("6.0.0").status is UpdateStatus.ERROR


@pytest.mark.parametrize(
    ("local", "remote", "status"),
    [
        (None, None, UpdateStatus.ERROR),
        ("abc", None, UpdateStatus.ERROR),
        ("abc", {"sha": "def"}, UpdateStatus.AVAILABLE),
        ("abc", {"sha": "abc"}, UpdateStatus.UPTODATE),
    ],
)
def test_dev(
    local: str | None,
    remote: dict[str, str] | None,
    status: UpdateStatus,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(updates, "current", lambda: local)
    monkeypatch.setattr(updates, "_fetch", lambda _: remote)

    result = updates.check("6.0.0-dev")

    assert result.status is status
    assert result.body is None


def test_fetch(monkeypatch: pytest.MonkeyPatch) -> None:
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self) -> bytes:
            return json.dumps({"sha": "abc"}).encode()

    monkeypatch.setattr(updates.urllib.request, "urlopen", lambda *args, **kwargs: Response())
    assert updates._fetch("https://example.invalid") == {"sha": "abc"}


def test_fetch_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(updates.urllib.request, "urlopen", lambda *args, **kwargs: (_ for _ in ()).throw(OSError()))
    assert updates._fetch("https://example.invalid") is None


def test_extract_release_notes() -> None:
    marker = updates.RELEASE_NOTES_MARKER
    notes = "### Added\n- Added a feature.\n\n### Changed\n- Changed existing behavior."
    body = (
        "## `December 09, 2026`\n\n"
        f"{marker}\n"
        f"{notes}\n"
        f"{marker}\n\n"
        "### Downloads\n\n"
        "| System | Build |\n"
        "| --- | --- |\n"
        "| Windows | Setup |\n\n"
        "**API Changelog:** [v6.7.0](https://example.com/changelog)\n"
        "**Full Changelog:** https://example.com/compare"
    )

    assert updates._extract_release_notes(body) == notes


@pytest.mark.parametrize(
    "body",
    [
        None,
        "",
        "Release body without markers",
        f"before\n{updates.RELEASE_NOTES_MARKER}\nnotes without closing marker",
        f"before\n{updates.RELEASE_NOTES_MARKER}\n\n{updates.RELEASE_NOTES_MARKER}\nafter",
    ],
)
def test_extract_release_notes_empty(body: str | None) -> None:
    assert updates._extract_release_notes(body) is None


def test_release_fetches_notes(monkeypatch: pytest.MonkeyPatch) -> None:
    marker = updates.RELEASE_NOTES_MARKER
    notes = "### Added\n- Added a feature.\n\n### Changed\n- Changed existing behavior."
    body = f"Release metadata\n\n{marker}\n{notes}\n{marker}\n\n### Downloads"
    requests: list[str] = []

    def fetch(url: str) -> dict[str, str]:
        requests.append(url)
        return {"tag_name": "v6.1.0", "body": body}

    monkeypatch.setattr(updates, "_fetch", fetch)

    result = updates.check("6.0.0")

    assert result.status is UpdateStatus.AVAILABLE
    assert result.version == "v6.1.0"
    assert result.url == f"https://github.com/{updates.REPO}/releases/tag/v6.1.0"
    assert result.body == notes
    assert requests == [f"https://api.github.com/repos/{updates.REPO}/releases/latest"]


@pytest.mark.parametrize(
    "body",
    [
        None,
        "Release body without markers",
        123,
    ],
)
def test_release_without_notes(body: object, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(updates, "_fetch", lambda _: {"tag_name": "v6.1.0", "body": body})

    result = updates.check("6.0.0")

    assert result.status is UpdateStatus.AVAILABLE
    assert result.version == "v6.1.0"
    assert result.body is None
