"""Keep Docs/despliegue.md honest.

Every script mentioned in the guide must exist, and every ``--flag`` written
after it on the same line must appear in that script's ``--help``. Relative
links (and their #anchors) must point at files and headings that exist.
Only ``--help`` is run: nothing touches ssh, rsync, apt or systemctl."""
import re
import subprocess
import unicodedata
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
GUIDE = REPO / "Docs" / "despliegue.md"
TOUCH_DOC = REPO / "Docs" / "modo_tactil.md"

SCRIPT_RE = re.compile(r"((?:[\w.-]+/)*)([\w-]+\.sh)\b")
FLAG_RE = re.compile(r"(?<![\w-])(--[a-z][a-z0-9-]*)")
# A command ends at a closing quote/backtick, a pipe, && or ; (or a comment).
COMMAND_END_RE = re.compile(r"[\"`|;&#)]")
LINK_RE = re.compile(r"\]\(([^)\s]+)\)")
REPO_PATH_RE = re.compile(r"(?<![\w/.-])((?:scripts|systemd|Docs|tests)/[\w./-]*[\w-])")


def _guide_text():
    return GUIDE.read_text(encoding="utf-8")


def _scripts_by_name():
    found = {}
    for path in list(REPO.glob("scripts/**/*.sh")) + list(REPO.glob("*.sh")):
        found.setdefault(path.name, []).append(path)
    return found


def _resolve_script(prefix, name):
    """Map a mention such as 'scripts/deploy/deploy.sh', '/home/X/scripts/...'
    or a bare 'deploy.sh' to the repository file."""
    candidates = _scripts_by_name().get(name, [])
    if "scripts/" in prefix:
        rel = "scripts/" + (prefix + name).split("scripts/", 1)[1]
        exact = [p for p in candidates if p.relative_to(REPO).as_posix() == rel]
        return exact[0] if exact else None
    # Bare name, ../name or the upstream installer's URL: a top-level script.
    return candidates[0] if len(candidates) == 1 else None


def _mentions():
    """(line, script path or None, mentioned text, [flags]) for every .sh."""
    out = []
    for line in _guide_text().splitlines():
        for m in SCRIPT_RE.finditer(line):
            prefix, name = m.group(1), m.group(2)
            rest = line[m.end():]
            end = COMMAND_END_RE.search(rest)
            if end:
                rest = rest[:end.start()]
            flags = FLAG_RE.findall(rest)
            out.append((line, _resolve_script(prefix, name), prefix + name, flags))
    return out


def _help(script):
    res = subprocess.run([str(script), "--help"], capture_output=True, text=True,
                         timeout=30, cwd=REPO)
    assert res.returncode == 0, f"{script} --help falló: {res.stderr}"
    return res.stdout + res.stderr


def test_guide_exists_and_mentions_the_scripts():
    text = _guide_text()
    for needed in ("scripts/deploy/deploy.sh", "scripts/kiosk/install_kiosk.sh",
                   "--install-deps", "--no-code", "ssh-copy-id",
                   "sudo systemctl stop plv-kiosk", "aconnect -l",
                   "git checkout feature/modo-tactil", "/touch/banco"):
        assert needed in text, needed


def test_every_script_mentioned_exists():
    mentions = _mentions()
    assert mentions
    for line, path, text, _ in mentions:
        assert path is not None and path.is_file(), f"no existe {text!r} en: {line}"


def test_every_flag_is_in_the_scripts_help():
    helps = {}
    checked = 0
    for line, path, text, flags in _mentions():
        if path is None or path.name == "autoinstall_bookworm.sh":
            # The upstream installer has no --help; the guide never gives it flags.
            assert not flags, f"{text} con opciones: {line}"
            continue
        if path not in helps:
            helps[path] = _help(path)
        for flag in flags:
            checked += 1
            assert re.search(re.escape(flag) + r"(?![\w-])", helps[path]), \
                f"{flag} no aparece en {path.name} --help (línea: {line})"
    assert checked >= 5  # the guide really does use script flags


def test_repo_paths_in_guide_exist():
    for m in REPO_PATH_RE.finditer(_guide_text()):
        rel = m.group(1)
        assert (REPO / rel).exists(), f"no existe {rel}"


def _slug(heading):
    """GitHub-style anchor: lowercase, keep letters/digits/spaces/hyphens."""
    text = unicodedata.normalize("NFC", heading.strip().lower())
    text = "".join(ch for ch in text if ch.isalnum() or ch in " -_")
    return text.replace(" ", "-")


def _anchors(md_path):
    return {_slug(m.group(1)) for m in
            re.finditer(r"^#{1,6}\s+(.+?)\s*$", md_path.read_text(encoding="utf-8"), re.M)}


@pytest.mark.parametrize("doc", [GUIDE, TOUCH_DOC, REPO / "README.md"],
                         ids=lambda p: p.name)
def test_relative_links_resolve(doc):
    for target in LINK_RE.findall(doc.read_text(encoding="utf-8")):
        if re.match(r"[a-z]+:", target):
            continue
        file_part, _, anchor = target.partition("#")
        dest = (doc.parent / file_part).resolve() if file_part else doc
        if doc.name == "README.md" and not file_part.startswith(("Docs/", "./Docs/")):
            continue  # upstream README: only check the links this fork added
        assert dest.exists(), f"{doc.name}: enlace roto {target}"
        if anchor and dest.suffix == ".md":
            assert anchor in _anchors(dest), f"{doc.name}: ancla inexistente {target}"


def test_touch_doc_and_readme_link_the_guide():
    assert "(despliegue.md)" in TOUCH_DOC.read_text(encoding="utf-8")
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "Docs/despliegue.md" in readme and "Docs/modo_tactil.md" in readme


def test_flags_quoted_alone_belong_to_our_scripts():
    """`--flag` written on its own (tables, notes) must be a real deploy/kiosk flag."""
    helps = _help(REPO / "scripts/deploy/deploy.sh") + _help(REPO / "scripts/kiosk/install_kiosk.sh")
    alone = set(re.findall(r"`(--[a-z][a-z0-9-]*)`", _guide_text()))
    assert {"--install-deps", "--no-code", "--no-songs"} <= alone
    for flag in alone:
        assert re.search(re.escape(flag) + r"(?![\w-])", helps), f"{flag} no existe"


def test_checker_catches_an_invented_flag(monkeypatch):
    monkeypatch.setattr(
        "test_docs_commands._guide_text",
        lambda: "```\nscripts/deploy/deploy.sh --no-code --sin-esto\n```\n")
    with pytest.raises(AssertionError, match="--sin-esto"):
        test_every_flag_is_in_the_scripts_help()
