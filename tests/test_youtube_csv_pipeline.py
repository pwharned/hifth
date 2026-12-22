from __future__ import annotations

from pathlib import Path

import pytest

from scripts.youtube_csv_pipeline import YoutubeSurah, read_manifest, run_batch


def test_manifest_accepts_canonical_headers_and_quoted_urls(tmp_path: Path) -> None:
    manifest = tmp_path / "surahs.csv"
    manifest.write_text(
        'surah,youtube_url\n5,"https://www.youtube.com/watch?v=abc,def"\n2,https://youtu.be/example\n',
        encoding="utf-8",
    )
    assert read_manifest(manifest) == [
        YoutubeSurah(5, "https://www.youtube.com/watch?v=abc,def"),
        YoutubeSurah(2, "https://youtu.be/example"),
    ]


def test_manifest_is_fully_validated_before_work_begins(tmp_path: Path) -> None:
    manifest = tmp_path / "surahs.csv"
    manifest.write_text(
        "surah,youtube_url\n5,https://youtu.be/one\n5,https://youtu.be/two\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="duplicate Surah 5"):
        read_manifest(manifest)


def test_batch_downloads_aligns_then_exports_once(monkeypatch, tmp_path: Path) -> None:
    events = []
    monkeypatch.setattr(
        "scripts.youtube_csv_pipeline.download_audio",
        lambda entry, raw_dir, force: events.append(("download", entry.surah, force)) or raw_dir / "x.mp3",
    )
    monkeypatch.setattr(
        "scripts.run_pipeline.run_surah",
        lambda surah, device, backend, strategy, raw_dir: events.append(
            ("align", surah, device, strategy, raw_dir)
        ) or True,
    )
    monkeypatch.setattr(
        "scripts.generate_anki_cards.main",
        lambda args: events.append(("deck", tuple(args))),
    )
    run_batch(
        [YoutubeSurah(2, "https://youtu.be/two"), YoutubeSurah(5, "https://youtu.be/five")],
        device="cpu",
        raw_dir=tmp_path / "raw",
        deck_path=tmp_path / "deck.apkg",
        deck_name="Quran::Test",
        force_download=False,
        export_deck=True,
    )
    assert events[:4] == [
        ("download", 2, False),
        ("align", 2, "cpu", "ayah", tmp_path / "raw"),
        ("download", 5, False),
        ("align", 5, "cpu", "ayah", tmp_path / "raw"),
    ]
    assert events[4][0] == "deck"
    assert events[4][1][-1] == "Quran::Test"
