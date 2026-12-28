"""Offline contract for relative links in the user-facing guides."""
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
ACTIVE_DOCS = (
    "README.md", "CONTRIBUTING.md", "CHANGELOG.md", "docs/AI_ASSISTANTS.md",
    "docs/ANTIGRAVITY.md", "docs/EGM_BRIDGE.md", "docs/EXAMPLES.md",
    "docs/GITHUB_ACTIONS.md", "docs/UNIVERSAL_GUIDE.md",
    "examples/demo-app/README.md", "examples/github-actions/README.md",
)
LINK = re.compile(r"\[[^\]\n]*\]\(([^()\s]+)\)")
HEADING = re.compile(r"^#{1,6}\s+(.+)$", flags=re.MULTILINE)


def anchors(path):
    seen = {}
    for heading in HEADING.findall(path.read_text(encoding="utf-8")):
        anchor = re.sub(r"[^\w -]", "", heading.strip().lower()).replace(" ", "-")
        repeat = seen.get(anchor, 0)
        seen[anchor] = repeat + 1
        yield anchor if repeat == 0 else f"{anchor}-{repeat}"


def test_local_documentation_links():
    errors = []
    for relative in ACTIVE_DOCS:
        document = ROOT / relative
        text = re.sub(r"^ *\x60\x60\x60[^\n]*\n.*?^ *\x60\x60\x60[ \t]*$",
                      "", document.read_text(encoding="utf-8"), flags=re.MULTILINE | re.DOTALL)
        for href in LINK.findall(text):
            url = urlsplit(href)
            if url.scheme or url.netloc:
                continue
            target = (document.parent / unquote(url.path)).resolve() if url.path else document
            if not target.is_relative_to(ROOT) or not target.exists():
                errors.append(f"{relative}: {href}")
            elif url.fragment and target.suffix.lower() == ".md" and unquote(url.fragment) not in set(anchors(target)):
                errors.append(f"{relative}: missing anchor in {href}")
    assert not errors, "\n".join(errors)
