"""The interface reads like a product: it never names the computer inside."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "webinterface"
NAME = re.compile(r"\bPi\b|raspberry|\bRPi\b", re.I)


def _visible(path):
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".html":
        text = re.sub(r"\{#.*?#\}|<!--.*?-->", "", text, flags=re.S)
    else:
        text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
        text = re.sub(r"(^|\s)//.*", "", text)
    return text


def test_no_page_names_the_raspberry_pi():
    files = list((ROOT / "templates").rglob("*.html")) + list((ROOT / "static/touch").glob("*.js"))
    files += [ROOT / "static/translations.js", ROOT / "static/index.js"] + list((ROOT / "static/js").glob("*.js"))
    found = [f"{p.name}: {m.group(0)}" for p in files for m in NAME.finditer(_visible(p))
             if not re.search(r"Math\.$", _visible(p)[:m.start()])]
    assert found == []
