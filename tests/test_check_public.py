"""Tests for the check that keeps private things out of the public repository."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import subprocess

import pytest

from tools import check_public

# Put together here, so that the check does not find them in this file.
HOST = ".hybird" + ".energy"
BUILD = "v" + "1234"


@pytest.mark.parametrize(
    "text",
    [
        "https://acme" + HOST + "/api/v1",
        "grafana.internal.hybird" + ".dev",
        "someone" + "@example.com",
        "/Us" + "ers/someone/Code",
        "Sync the client to " + BUILD,
        "-----BEGIN RSA PRIV" + "ATE KEY-----",
        "the codename, spelled Out",
    ],
)
def test_private_text_is_found(text: str) -> None:
    """Each kind of private text is reported."""
    assert list(check_public.find(text, ["spelled out"]))


@pytest.mark.parametrize(
    "text",
    [
        "https://api" + HOST + "/api/v1",
        "https://hybird.energy",
        "Release v1.2.3",
        "v2026.11.0",
        "ghcr.io/home-assistant/home-assistant:2026.11.0",
        "actions/checkout@v7",
        "cryptic",
    ],
)
def test_public_text_is_not(text: str) -> None:
    """Ordinary text passes, including words that contain a private one."""
    assert not list(check_public.find(text, ["crypt"]))


def test_private_text_is_not_repeated() -> None:
    """The report itself ends up in a public CI log."""
    found = list(check_public.find("https://codename" + HOST, ["codename"]))

    assert found == ["host that is not public", "private term"]


@pytest.fixture
def git(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[..., None]:
    """Run git in an empty repository that the check looks at."""
    monkeypatch.setattr(check_public, "ROOT", tmp_path)
    # A git hook or `git rebase --exec` sets these, and git then ignores the folder.
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(name, raising=False)

    def run(*args: str) -> None:
        identity = ("-c", "user.name=T", "-c", "user.email=t")
        subprocess.run(["git", *identity, *args], cwd=tmp_path, check=True)  # noqa: S603, S607

    run("init", "-q")
    return run


def test_commit_may_say_who_wrote_it(git: Callable[..., None]) -> None:
    """Dependabot and squash merges name people the way the author field does."""
    author = "dependabot[bot] <support" + "@github.com>"
    git("commit", "-qm", f"Bump a\n\nSigned-off-by: {author}", "--allow-empty")
    git("commit", "-qm", f"Ask {author}", "--allow-empty")

    found = [list(check_public.find(t, [])) for _, t in check_public.commits("HEAD")]
    assert [len(what) for what in found] == [1, 0]


def test_removed_line_is_found_in_its_commit(
    tmp_path: Path, git: Callable[..., None]
) -> None:
    """Deleting a line in a later commit does not unpublish it."""
    for content in ("secret " + BUILD, "fine"):
        (tmp_path / "file").write_text(content)
        git("add", ".")
        git("commit", "-qm", "Change a file")

    def found(texts) -> list[str]:
        return [what for _, text in texts for what in check_public.find(text, [])]

    assert found(check_public.files()) == []
    assert found(check_public.commits("HEAD")) == ["build number of Hybird's API"]


def test_private_terms_come_from_the_git_folder(
    tmp_path: Path, git: Callable[..., None], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The list is found there, where it cannot be committed, and in a variable."""
    (tmp_path / ".git/private-terms").write_text("one\n\ntwo\n")
    monkeypatch.setenv("PRIVATE_TERMS", "three")

    assert check_public.private_terms() == ["three", "one", "two"]
