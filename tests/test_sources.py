import ast
import re
import urllib.request
from pathlib import Path

import pytest

from producer import sources, youtube

SRC = Path(sources.__file__).parent
_URL = re.compile(r"^[a-z][a-z0-9+.-]*://\S+$")


def _write(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "sources.yaml"
    path.write_text(body, encoding="utf-8")
    return path


GOOD = """
sources:
  - id: api-one
    kind: api
    what: something
    urls: [https://api.example.org/v1/]
    basis: allowed
    terms: https://example.org/terms
  - id: files-one
    kind: files
    what: files
    basis: allowed
    terms: https://example.org/terms
"""


def test_the_real_list_loads() -> None:
    listed = sources.whitelist()
    assert listed["youtube-data-api"].kind == "api"
    assert sources.require("stats-v1-exports").kind == "files"


def test_every_url_in_the_code_is_on_the_list() -> None:
    """A new source without a whitelist entry fails here (spec criterion 2, ADR 009)."""
    urls = []
    for file in sorted(SRC.rglob("*.py")):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if _URL.match(node.value.strip()):
                    urls.append((file.name, node.value.strip()))
    assert urls, "expected at least the YouTube Data API url"
    for name, url in urls:
        try:
            sources.check_url(url)
        except sources.SourceError as error:
            pytest.fail(f"{name}: {error}")


def test_url_not_on_the_list_is_refused(tmp_path: Path) -> None:
    path = _write(tmp_path, GOOD)
    assert sources.check_url("https://api.example.org/v1/things?x=1", path).id == "api-one"
    for url in (
        "https://socialblade.com/youtube/channel/x",
        "http://api.example.org/v1/things",  # not https
        "https://api.example.org/v2/things",  # other path
        "https://api.example.org.evil.net/v1/",  # look-alike host
        "https://www.youtube.com/@somebody/videos",  # scraping pages
    ):
        with pytest.raises(sources.SourceError, match="not on the lawful source list"):
            sources.check_url(url, path)


def test_unknown_source_id_is_refused(tmp_path: Path) -> None:
    path = _write(tmp_path, GOOD)
    with pytest.raises(sources.SourceError, match="'scraped-site' is not on the lawful list"):
        sources.require("scraped-site", path)


@pytest.mark.parametrize(
    ("change", "match"),
    [
        (
            (
                "terms: https://example.org/terms\n  - id: files-one",
                "terms: http://x\n  - id: files-one",
            ),
            "terms must be an https link",
        ),
        (
            (
                "basis: allowed\n    terms: https://example.org/terms\n  - id: files-one",
                "terms: https://example.org/terms\n  - id: files-one",
            ),
            "has no 'basis'",
        ),
        (("kind: files", "kind: scrape"), "kind must be one of"),
        (("urls: [https://api.example.org/v1/]", "urls: []"), "has no urls"),
        (
            ("urls: [https://api.example.org/v1/]", "urls: [https://api.example.org/v1]"),
            "must be https",
        ),
        (
            ("urls: [https://api.example.org/v1/]", "urls: [http://api.example.org/v1/]"),
            "http only to this machine",
        ),
        (("id: files-one", "id: api-one"), "listed twice"),
        (
            (
                "kind: files\n    what: files",
                "kind: files\n    urls: [https://x.org/]\n    what: files",
            ),
            "must not have urls",
        ),
    ],
)
def test_bad_list_fails_clearly(tmp_path: Path, change: tuple[str, str], match: str) -> None:
    old, new = change
    assert old in GOOD
    with pytest.raises(sources.SourceError, match=match):
        sources.whitelist(_write(tmp_path, GOOD.replace(old, new, 1)))


def test_youtube_transport_checks_before_sending(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[str] = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: sent.append(a[0]))
    monkeypatch.setattr(youtube, "API", "https://scraper.example.net/youtube/")
    with pytest.raises(sources.SourceError, match="scraper.example.net"):
        youtube.http_fetch("secret-key")("channels", {"id": "x"})
    assert sent == []
