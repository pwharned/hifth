"""Fetch and package the QCF4 15-line Madinah Mushaf layout."""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

DATA_BASE = "https://raw.githubusercontent.com/MohamadHajjRabee/quran-qcf4/main"
FONT_BASE = "https://cdn.jsdelivr.net/gh/MohamadHajjRabee/quran-qcf4@main/fonts-woff2"


def _download(url: str, destination: Path) -> Path:
    if destination.exists():
        return destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            temporary.write_bytes(response.read())
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination


def _json(url: str, destination: Path) -> dict:
    return json.loads(_download(url, destination).read_text(encoding="utf-8"))


def pages_for_ayahs(ayah_keys: list[tuple[int, int]], cache_dir: Path) -> list[int]:
    index = _json(f"{DATA_BASE}/verses.json", cache_dir / "verses.json")
    return sorted({int(index[f"{surah}:{ayah}"]["page"]) for surah, ayah in ayah_keys})


def page_by_ayah(ayah_keys: list[tuple[int, int]], cache_dir: Path) -> dict[tuple[int, int], int]:
    """Map each ayah to the canonical page on which it begins."""
    index = _json(f"{DATA_BASE}/verses.json", cache_dir / "verses.json")
    return {key: int(index[f"{key[0]}:{key[1]}"]["page"]) for key in ayah_keys}


def load_pages(page_numbers: list[int], cache_dir: Path) -> list[dict]:
    pages = []
    for page_number in page_numbers:
        padded = f"{page_number:03d}"
        pages.append(_json(f"{DATA_BASE}/pages/{padded}.json", cache_dir / "pages" / f"{padded}.json"))
    return pages


def package_fonts(pages: list[dict], cache_dir: Path, media_dir: Path) -> list[Path]:
    font_names = {"QCF4_QBSML"}
    for page in pages:
        if page.get("font"):
            font_names.add(page["font"])
        for line in page["lines"]:
            font_names.update(word["font"] for word in line["words"] if word.get("font"))

    packaged = []
    for font_name in sorted(font_names):
        source_name = f"{font_name}.woff2" if font_name == "QCF4_QBSML" else f"{font_name}_W.woff2"
        source = _download(f"{FONT_BASE}/{source_name}", cache_dir / "fonts" / source_name)
        destination = media_dir / f"_{source_name}"
        destination.write_bytes(source.read_bytes())
        packaged.append(destination)
    return packaged


def compact_pages(pages: list[dict]) -> list[dict]:
    """Keep only fields needed by the card renderer."""
    return [
        {
            "page": page["page"],
            "font": page["font"],
            "lines": [
                [
                    {
                        "c": word["char"],
                        "f": word["font"],
                        "v": word.get("verse_key", ""),
                        "y": word.get("type", "word"),
                    }
                    for word in line["words"]
                ]
                for line in page["lines"]
            ],
        }
        for page in pages
    ]
