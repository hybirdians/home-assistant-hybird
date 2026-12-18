"""Check that nothing private is about to become public.

Looks at every file in the repository, and with --commits or --push also at the messages
and added lines of those commits, because a public commit stays readable after a later
one removes the line.

Usage:
    python -m tools.check_public [--commits RANGE] [--text TEXT ...]
    python -m tools.check_public --push REMOTE    (git's pre-push hook)

Words that may not even be named here go one per line in the file .git/private-terms, or
in the environment variable PRIVATE_TERMS. A finding names the place and the rule, never
the text, since the report ends up in a public CI log.
"""

from __future__ import annotations

import argparse
from collections.abc import Iterator
from itertools import chain
import os
from pathlib import Path
import re
import subprocess
import sys

import yaml

from tools.api_contract import OUTPUT, ContractError, Projector

ROOT = Path(__file__).resolve().parent.parent

# `help` is Hybird's help site. `api`, `test` and single letters appear in tests; the
# rest are placeholders in texts.
PUBLIC_HOSTS = {"www", "help", "api", "test", "a", "b", "your-company", "dit-firma"}

type Located = tuple[str, str]

RULES = {
    "host that is not public": re.compile(
        r"(?<![\w.-])(?P<host>[\w-]+(?:\.[\w-]+)*)\.hybird\.(?:energy|dev)\b", re.I
    ),
    "e-mail address": re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}", re.I),
    "path in somebody's home folder": re.compile(
        r"/(?:Users|home)/[a-z][\w.-]*/", re.I
    ),
    "build number of Hybird's API": re.compile(r"(?<![\w.])v\d{3,}(?![\w.])"),
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
}


# Says who wrote a commit, which its author field does already.
TRAILER = re.compile(r"^(?:Signed-off-by|Co-authored-by): .*$", re.I | re.M)


def _is_public(rule: str, match: re.Match[str]) -> bool:
    return rule == "host that is not public" and match["host"].lower() in PUBLIC_HOSTS


def private_terms() -> list[str]:
    """Return the words to look for without naming them."""
    text = os.environ.get("PRIVATE_TERMS", "")
    # The common folder is the same for every worktree.
    file = ROOT / _git("rev-parse", "--git-common-dir").strip() / "private-terms"
    if file.exists():
        text += "\n" + file.read_text()
    return [line.strip() for line in text.splitlines() if line.strip()]


def find(text: str, terms: list[str]) -> Iterator[str]:
    """Yield the rules that a text breaks."""
    for rule, pattern in RULES.items():
        if any(not _is_public(rule, match) for match in pattern.finditer(text)):
            yield rule
    if any(re.search(rf"(?<!\w){re.escape(t)}(?!\w)", text, re.I) for t in terms):
        yield "private term"


def _git(*args: str) -> str:
    return subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        errors="replace",
    ).stdout


def files() -> Iterator[Located]:
    """Yield the lines of every file that git tracks or would add."""
    listed = _git("ls-files", "-z", "--cached", "--others", "--exclude-standard")
    for name in sorted(set(filter(None, listed.split("\0")))):
        yield name, name
        path = ROOT / name
        if not path.is_file() or b"\0" in (content := path.read_bytes()):
            continue
        for number, line in enumerate(content.decode(errors="replace").splitlines(), 1):
            yield f"{name}:{number}", line


def commits(*revisions: str) -> Iterator[Located]:
    """Yield the messages and added lines of commits."""
    for sha in _git("rev-list", *revisions).split():
        where = f"commit {sha[:9]}"
        message = _git("show", "-s", "--format=%B", sha)
        yield f"{where}, message", TRAILER.sub("", message)
        for line in _git("show", "--format=", "--unified=0", "-m", sha).splitlines():
            if line.startswith("+"):
                yield where, line[1:]


def pushed(remote: str) -> Iterator[Located]:
    """Yield what a push publishes, from the refs git hands to the pre-push hook."""
    for line in sys.stdin:
        _, sha, remote_ref, _ = line.split()
        if set(sha) == {"0"}:
            continue
        yield "name of the pushed branch or tag", remote_ref
        yield from commits(sha, "--not", f"--remotes={remote}")


def check_contract() -> Iterator[Located]:
    """Yield a finding unless the contract is exactly what the tool would write."""
    where = str(OUTPUT.relative_to(ROOT))
    contract = yaml.safe_load(OUTPUT.read_text())
    try:
        expected = Projector(contract).contract()
    except (ContractError, KeyError) as err:
        yield where, f"does not match tools/api_contract.py: {err}"
        return
    if contract != expected:
        yield where, "holds more than tools/api_contract.py lists"


def main() -> int:
    """Report everything private, and fail if there is any."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--commits", metavar="RANGE")
    parser.add_argument("--push", metavar="REMOTE")
    parser.add_argument("--text", action="append", default=[])
    options = parser.parse_args()

    terms = private_terms()
    texts = chain(files(), (("--text", text) for text in options.text))
    if options.commits:
        texts = chain(texts, commits(options.commits))
    if options.push:
        texts = chain(texts, pushed(options.push))
    findings = dict.fromkeys(
        chain(
            check_contract(),
            ((where, rule) for where, text in texts for rule in find(text, terms)),
        )
    )
    for where, what in findings:
        print(f"{where}: {what}")
    if findings:
        return 1
    print(f"Nothing private found ({len(terms)} private terms checked)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
