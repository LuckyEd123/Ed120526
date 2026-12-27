"""Build the GitHub Pages artifact from the navigation pages and their files."""

from __future__ import annotations

import re
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parent
PAGES = {
    Path("index.html"),
    Path("gods-spectrum-to-life/index.html"),
    Path("empowerment/index.html"),
    Path("victory/index.html"),
    Path("victory-pending/index.html"),
    Path("gods-personal-testimony/index.html"),
    Path("workcover-archive/index.html"),
}
SITE_FILES = {Path("CNAME"), Path("robots.txt"), Path("sitemap.xml")}
ASSET_SUFFIXES = ("pdf", "mp3", "mp4", "webm", "jpg", "jpeg", "png", "ico", "js", "css")


class References(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.urls: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.urls.extend(value for name, value in attrs if name in {"href", "src", "poster"} and value)


def local_file(page: Path, url: str) -> Path | None:
    parsed = urlsplit(url)
    if parsed.scheme or parsed.netloc or not parsed.path or url.startswith(("#", "//")):
        return None
    path = (ROOT / page.parent / unquote(parsed.path.lstrip("/"))).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError(f"Reference outside repo: {page}: {url}")
    if path.is_dir():
        path /= "index.html"
    return path.relative_to(ROOT)


def build(destination: Path) -> set[Path]:
    files = PAGES | SITE_FILES
    for page in PAGES:
        source = (ROOT / page).read_text(encoding="utf-8")
        refs = References()
        refs.feed(source)
        # Include files assigned to in-page readers and audio players by JavaScript.
        dynamic = re.findall(r"['\"]([^'\"]+\.(?:" + "|".join(ASSET_SUFFIXES) + r")(?:[#?][^'\"]*)?)['\"]", source, re.I)
        for url in refs.urls + dynamic:
            path = local_file(page, url)
            if path is None:
                continue
            if path.suffix.lower() == ".html" and path not in PAGES:
                raise ValueError(f"Non-navigation HTML referenced by {page}: {path}")
            if not (ROOT / path).is_file():
                raise FileNotFoundError(f"Missing file referenced by {page}: {path}")
            files.add(path)

    if destination.exists():
        shutil.rmtree(destination)
    for path in sorted(files):
        target = destination / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / path, target)
    (destination / ".nojekyll").touch()
    return files


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tmp/public-site"
    selected = build(target.resolve())
    print(f"Built {len(selected)} files in {target}")
    print("HTML pages: " + ", ".join(str(path) for path in sorted(selected) if path.suffix == ".html"))
