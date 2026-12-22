#!/usr/bin/env python3
"""Download Surah recitations from a CSV and run the canonical card pipeline."""
from __future__ import annotations

import argparse
import csv
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RAW_DIR = REPO_ROOT / "data" / "raw_audio"
DEFAULT_DECK = REPO_ROOT / "data" / "output" / "anki" / "quran_quarter_hizb.apkg"


@dataclass(frozen=True)
class YoutubeSurah:
    surah: int
    youtube_url: str


def read_manifest(path: Path) -> list[YoutubeSurah]:
    with path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames:
            raise ValueError("CSV must have a header row")
        normalized = {name.strip().lower(): name for name in reader.fieldnames}
        surah_column = normalized.get("surah") or normalized.get("surah_number")
        url_column = normalized.get("youtube_url") or normalized.get("url") or normalized.get("youtube")
        if not surah_column or not url_column:
            raise ValueError("CSV headers must include surah and youtube_url")
        entries: list[YoutubeSurah] = []
        seen: set[int] = set()
        for line_number, row in enumerate(reader, start=2):
            raw_surah = (row.get(surah_column) or "").strip()
            url = (row.get(url_column) or "").strip()
            if not raw_surah and not url:
                continue
            try:
                surah = int(raw_surah)
            except ValueError as exc:
                raise ValueError(f"line {line_number}: invalid Surah number {raw_surah!r}") from exc
            if not 1 <= surah <= 114:
                raise ValueError(f"line {line_number}: Surah must be between 1 and 114")
            parsed = urlparse(url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError(f"line {line_number}: invalid YouTube URL {url!r}")
            if surah in seen:
                raise ValueError(f"line {line_number}: duplicate Surah {surah}")
            seen.add(surah)
            entries.append(YoutubeSurah(surah, url))
    if not entries:
        raise ValueError("CSV contains no Surah rows")
    return entries


def download_audio(entry: YoutubeSurah, raw_dir: Path, force: bool = False) -> Path:
    if shutil.which("yt-dlp") is None:
        raise RuntimeError("yt-dlp is not installed or not on PATH")
    raw_dir.mkdir(parents=True, exist_ok=True)
    destination = raw_dir / f"{entry.surah:03d}.mp3"
    if destination.exists() and not force:
        print(f"Reuse       : {destination}")
        return destination
    command = [
        "yt-dlp",
        "--no-playlist",
        "--remote-components", "ejs:github",
        "--extractor-args", "youtube:player_client=default,-android_vr,-android_sdkless",
        "-x", "--audio-format", "mp3",
        "-o", str(raw_dir / f"{entry.surah:03d}.%(ext)s"),
    ]
    if force:
        command.append("--force-overwrites")
    command.append(entry.youtube_url)
    print(f"Download    : Surah {entry.surah} ← {entry.youtube_url}")
    subprocess.run(command, check=True)
    if not destination.exists():
        raise RuntimeError(f"yt-dlp completed but did not create {destination}")
    return destination


def run_batch(
    entries: list[YoutubeSurah],
    *,
    device: str,
    raw_dir: Path,
    deck_path: Path,
    deck_name: str,
    force_download: bool,
    export_deck: bool,
) -> None:
    from scripts.generate_anki_cards import main as generate_deck
    from scripts.run_pipeline import DEFAULT_BACKEND_DIR, run_surah

    previous_cwd = Path.cwd()
    os.chdir(REPO_ROOT)
    try:
        for entry in entries:
            download_audio(entry, raw_dir, force_download)
            print(f"Pipeline    : Surah {entry.surah}")
            if not run_surah(entry.surah, device, DEFAULT_BACKEND_DIR, "ayah", raw_dir):
                raise RuntimeError(f"canonical pipeline failed for Surah {entry.surah}")
        if export_deck:
            print(f"Deck        : {deck_path}")
            generate_deck(["--out", str(deck_path), "--deck-name", deck_name])
    finally:
        os.chdir(previous_cwd)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Download Quran recitations listed in a CSV, align them, and build the Anki deck."
    )
    parser.add_argument("csv_file", type=Path)
    parser.add_argument("--device", choices=("cuda", "cpu"), default="cuda")
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--out", type=Path, default=DEFAULT_DECK)
    parser.add_argument("--deck-name", default="Quran::Quarter-Hizb Memorization")
    parser.add_argument("--force-download", action="store_true")
    parser.add_argument("--no-deck", action="store_true", help="download and align without exporting Anki")
    args = parser.parse_args(argv)
    entries = read_manifest(args.csv_file)
    print(f"Manifest    : {len(entries)} Surah(s): {[entry.surah for entry in entries]}")
    run_batch(
        entries,
        device=args.device,
        raw_dir=args.raw_dir,
        deck_path=args.out,
        deck_name=args.deck_name,
        force_download=args.force_download,
        export_deck=not args.no_deck,
    )


if __name__ == "__main__":
    main()
