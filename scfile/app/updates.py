import json
import urllib.request
from typing import Any, NamedTuple

from scfile import __repository__ as REPO
from scfile.app.consts import UPDATE_CHECK_TIMEOUT_SECS
from scfile.app.enums import UpdateStatus as Status

from . import files
from .version import Version


RELEASE_NOTES_MARKER = "<!-- Release Notes -->"


class UpdateCheck(NamedTuple):
    status: Status
    message: str
    url: str
    version: str | None = None
    body: str | None = None


def check(semver: str) -> UpdateCheck:
    """Check GitHub for a newer version."""

    v = Version.parse(semver)
    if not v:
        return UpdateCheck(Status.ERROR, f"invalid version format '{semver}'", "")

    if v.is_dev:
        return _check_dev(v)

    return _check_release(v)


def current() -> str | None:
    """Read local commit SHA from bundled file."""

    try:
        commit = files.resource("commit")
        if commit.exists():
            return commit.read_text().strip()

    except Exception:
        pass

    return None


def _fetch(url: str) -> dict[str, Any] | None:
    headers = {"User-Agent": f"{REPO}", "Cache-Control": "no-cache"}

    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=UPDATE_CHECK_TIMEOUT_SECS) as response:
            return json.loads(response.read().decode())

    except Exception:
        return None


def _extract_release_notes(body: str | None) -> str | None:
    if not body:
        return None

    _, opening, remainder = body.partition(RELEASE_NOTES_MARKER)
    if not opening:
        return None

    notes, closing, _ = remainder.partition(RELEASE_NOTES_MARKER)
    if not closing:
        return None

    return notes.strip() or None


def _check_dev(v: Version) -> UpdateCheck:
    sha = current()
    if not sha:
        url = f"https://github.com/{REPO}/releases/tag/{v.tag}"
        return UpdateCheck(Status.ERROR, "update check unavailable", url)

    data = _fetch(f"https://api.github.com/repos/{REPO}/commits/{v.tag}")
    if not data:
        return UpdateCheck(Status.ERROR, "network error", "")

    remote_sha = data.get("sha")
    if remote_sha != sha:
        return UpdateCheck(Status.AVAILABLE, "", f"https://github.com/{REPO}/releases/tag/{v.tag}", v.tag)

    return UpdateCheck(Status.UPTODATE, "", "")


def _check_release(v: Version) -> UpdateCheck:
    data = _fetch(f"https://api.github.com/repos/{REPO}/releases/latest")
    if data is None:
        return UpdateCheck(Status.ERROR, "network error", "")

    tag = data.get("tag_name", "")
    remote_v = Version.parse(tag)
    if not remote_v:
        return UpdateCheck(Status.ERROR, f"invalid remote version format '{tag}'", "")

    if remote_v > v:
        body = data.get("body")
        notes = _extract_release_notes(body if isinstance(body, str) else None)
        return UpdateCheck(Status.AVAILABLE, "", f"https://github.com/{REPO}/releases/tag/{tag}", tag, notes)

    return UpdateCheck(Status.UPTODATE, "", "")
