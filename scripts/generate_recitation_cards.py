#!/usr/bin/env python3
"""Generate cumulative listen-and-recite Quarter-Hizb Anki cards."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import genanki

from flashcards.media import MediaProcessingError, concat_audio, trim_audio
try:
    from scripts.anki_export import quran_data as qd
    from scripts.anki_export import qcf4
    from scripts.anki_export.recitation_templates import BACK_TEMPLATE, CSS, FRONT_TEMPLATE
except ModuleNotFoundError:
    from anki_export import quran_data as qd
    from anki_export import qcf4
    from anki_export.recitation_templates import BACK_TEMPLATE, CSS, FRONT_TEMPLATE

REPO_ROOT = Path(__file__).resolve().parent.parent
VERIFIED_DIR = REPO_ROOT / "data" / "output" / "verified"
AYAH_VERIFIED_DIR = REPO_ROOT / "data" / "output" / "ayah_verified"
TEXT_DIR = REPO_ROOT / "data" / "text"
AUDIO_DIR = REPO_ROOT / "data" / "processed_audio"
DEFAULT_OUT = REPO_ROOT / "data" / "output" / "anki" / "quran_quarter_hizb.apkg"
QCF4_CACHE_DIR = REPO_ROOT / "data" / "qcf4"
# Reuse the original Quarter-Hizb identity so imports update existing notes and
# preserve review scheduling instead of creating a parallel experimental deck.
MODEL_ID = 1607392837
DECK_ID = 1607392900
AUDIO_PAD_MS = 250
AUDIO_VERSION = "ayah_v1"


def audio_filename(qh_id: int) -> str:
    """Versioned so Anki never reuses media from an older exercise format."""
    return f"qh_recitation_{AUDIO_VERSION}_{qh_id:03d}.mp3"


def load_surah_words(surah_number: int) -> list[dict] | None:
    path = VERIFIED_DIR / f"{surah_number:03d}_aligned.json"
    if path.exists():
        with path.open(encoding="utf-8") as source:
            return json.load(source)["words"]
    text_path = TEXT_DIR / f"{surah_number:03d}_uthmani.json"
    if text_path.exists():
        return json.loads(text_path.read_text(encoding="utf-8"))
    return None


def load_ayah_boundaries(surah_number: int) -> dict[int, dict] | None:
    path = AYAH_VERIFIED_DIR / f"{surah_number:03d}_ayahs.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return {int(item["ayah"]): item for item in data["ayahs"]}


def group_ayahs(
    segments: list[qd.Segment],
    cache: dict[int, list[dict] | None],
    boundary_cache: dict[int, dict[int, dict] | None] | None = None,
) -> list[dict]:
    ayahs: list[dict] = []
    for segment in segments:
        words = cache[segment.surah_number] or []
        for ayah_number in range(segment.start_ayah, segment.end_ayah + 1):
            ayah_words = [word for word in words if word["ayah"] == ayah_number]
            if ayah_words:
                boundary = (boundary_cache or {}).get(segment.surah_number)
                timing = boundary.get(ayah_number) if boundary else None
                ayahs.append({
                    "surah": segment.surah_number,
                    "number": ayah_number,
                    "text": " ".join(word["text"] for word in ayah_words),
                    "start_ms": timing["start_ms"] if timing else ayah_words[0]["start_ms"],
                    "end_ms": timing["end_ms"] if timing else ayah_words[-1]["end_ms"],
                    "boundary_strategy": timing.get("strategy") if timing else "legacy_word",
                })
    return ayahs


def _audio_groups(ayahs: list[dict]) -> list[list[dict]]:
    groups: list[list[dict]] = []
    for ayah in ayahs:
        if not groups or groups[-1][-1]["surah"] != ayah["surah"]:
            groups.append([])
        groups[-1].append(ayah)
    return groups


def assign_contiguous_boundaries(ayahs: list[dict]) -> None:
    """Convert noisy word edges into gapless, non-overlapping ayah spans.

    Forced alignment can end an ayah before its trailing recitation has
    finished, or copy a nearby timestamp across an ayah boundary. For a
    positive gap, assign the entire interval to the preceding ayah so it cannot
    be cut off. For an overlap, split the overlap at its midpoint. The first
    and last ayahs retain a small outer pad.
    """
    for group in _audio_groups(ayahs):
        direct = all(str(item.get("boundary_strategy", "")).startswith("canonical_") for item in group)
        group[0]["playback_start_ms"] = (
            float(group[0]["start_ms"])
            if direct else max(0.0, group[0]["start_ms"] - AUDIO_PAD_MS)
        )
        for current, following in zip(group, group[1:]):
            current_end = float(current["end_ms"])
            following_start = float(following["start_ms"])
            boundary = (
                following_start
                if following_start >= current_end
                else (current_end + following_start) / 2.0
            )
            current["playback_end_ms"] = boundary
            following["playback_start_ms"] = boundary
        group[-1]["playback_end_ms"] = (
            float(group[-1]["end_ms"])
            if direct else group[-1]["end_ms"] + AUDIO_PAD_MS
        )


def assign_audio_offsets(ayahs: list[dict]) -> None:
    """Assign positions in the normal, contiguous QH audio clip."""
    assign_contiguous_boundaries(ayahs)
    cursor = 0.0
    for group in _audio_groups(ayahs):
        source_start = group[0]["playback_start_ms"]
        source_end = group[-1]["playback_end_ms"]
        for ayah in group:
            ayah["audio_start_ms"] = cursor + ayah["playback_start_ms"] - source_start
            ayah["audio_end_ms"] = cursor + ayah["playback_end_ms"] - source_start
        cursor += source_end - source_start


def build_timeline(ayahs: list[dict], *_legacy: object) -> list[dict]:
    """One new-ayah listening round followed by cumulative recall per Mushaf page."""
    assign_audio_offsets(ayahs)
    page_starts: dict[int, int] = {}
    timeline = []
    for index, ayah in enumerate(ayahs):
        page = int(ayah.get("page", 0))
        page_starts.setdefault(page, index)
        block_start = page_starts[page]
        recite_ms = sum(
            item["audio_end_ms"] - item["audio_start_ms"]
            for item in ayahs[block_start:index + 1]
        )
        timeline.append({
            "round": index + 1,
            "page": page,
            "start": block_start,
            "through": index + 1,
            "audio_start_ms": round(ayah["audio_start_ms"]),
            "audio_end_ms": round(ayah["audio_end_ms"]),
            "recite_ms": round(recite_ms),
        })
    return timeline


def full_text_html(ayahs: list[dict]) -> str:
    return "".join(
        f'{ayah["text"]} <span class="ayah-marker">{ayah["number"]}</span>' for ayah in ayahs
    )


def build_exercise_audio(qh_id: int, ayahs: list[dict], media_dir: Path) -> Path:
    """Build one ordinary QH clip; repetition and pauses are controlled by the card."""
    temporary: list[Path] = []
    try:
        clips = []
        for index, group in enumerate(_audio_groups(ayahs), start=1):
            assign_contiguous_boundaries(group)
            clip = media_dir / f"_tmp_recite_{qh_id:03d}_segment_{index}.mp3"
            source = AUDIO_DIR / f'{group[0]["surah"]:03d}.wav'
            trim_audio(
                source, clip, group[0]["playback_start_ms"], group[-1]["playback_end_ms"],
            )
            clips.append(clip)
            temporary.append(clip)
        destination = media_dir / audio_filename(qh_id)
        concat_audio(clips, destination)
        assign_audio_offsets(ayahs)
        return destination
    finally:
        for path in temporary:
            path.unlink(missing_ok=True)


def build_model() -> genanki.Model:
    return genanki.Model(
        MODEL_ID,
        "Quran Quarter-Hizb Recitation",
        fields=[
            {"name": "QHId"}, {"name": "SurahLabel"}, {"name": "WordsJson"},
            {"name": "FullTextHtml"}, {"name": "AudioTag"},
        ],
        templates=[{"name": "QH Card", "qfmt": FRONT_TEMPLATE, "afmt": BACK_TEMPLATE}],
        css=CSS,
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--qh-start", type=int, default=1)
    parser.add_argument("--qh-end", type=int, default=240)
    parser.add_argument("--no-audio", action="store_true")
    parser.add_argument("--reuse-audio", action="store_true", help="reuse an existing generated QH MP3")
    parser.add_argument("--no-mushaf", action="store_true", help="useful for offline structural tests")
    parser.add_argument(
        "--allow-word-boundary-fallback", action="store_true",
        help="use legacy word timestamps when verified direct ayah alignment is unavailable",
    )
    parser.add_argument("--deck-name", default="Quran::Quarter-Hizb Memorization")
    args = parser.parse_args(argv)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    media_dir = args.out.parent / "media"
    media_dir.mkdir(parents=True, exist_ok=True)

    cache: dict[int, list[dict] | None] = {}
    boundary_cache: dict[int, dict[int, dict] | None] = {}
    model = build_model()
    deck = genanki.Deck(DECK_ID, args.deck_name)
    package_media: list[str] = []
    generated: list[int] = []
    skipped: list[tuple[int, object]] = []

    for qh_id in range(args.qh_start, args.qh_end + 1):
        segments = qd.segments_for_qh(qh_id)
        for surah in {segment.surah_number for segment in segments}:
            cache.setdefault(surah, load_surah_words(surah))
            boundary_cache.setdefault(surah, load_ayah_boundaries(surah))
        missing = [segment.surah_number for segment in segments if cache[segment.surah_number] is None]
        if missing:
            skipped.append((qh_id, sorted(set(missing))))
            continue
        missing_boundaries = [
            segment.surah_number for segment in segments
            if boundary_cache[segment.surah_number] is None
        ]
        if missing_boundaries and not args.allow_word_boundary_fallback:
            skipped.append((qh_id, f"missing verified ayah alignment for Surahs {sorted(set(missing_boundaries))}"))
            continue
        ayahs = group_ayahs(segments, cache, boundary_cache)
        if not ayahs:
            skipped.append((qh_id, "no ayahs in range"))
            continue

        mushaf_json = "[]"
        if not args.no_mushaf:
            try:
                ayah_keys = [(ayah["surah"], ayah["number"]) for ayah in ayahs]
                page_lookup = qcf4.page_by_ayah(ayah_keys, QCF4_CACHE_DIR)
                for ayah in ayahs:
                    ayah["page"] = page_lookup[(ayah["surah"], ayah["number"])]
                pages = qcf4.load_pages(sorted(set(page_lookup.values())), QCF4_CACHE_DIR)
                fonts = qcf4.package_fonts(pages, QCF4_CACHE_DIR, media_dir)
                for font in fonts:
                    if str(font) not in package_media:
                        package_media.append(str(font))
                mushaf_json = json.dumps(
                    qcf4.compact_pages(pages), ensure_ascii=False, separators=(",", ":")
                )
            except (OSError, KeyError, ValueError, json.JSONDecodeError) as exc:
                skipped.append((qh_id, f"Mushaf data failed: {exc}"))
                continue
        else:
            for ayah in ayahs:
                ayah["page"] = 0

        audio_tag = ""
        if not args.no_audio:
            try:
                audio_path = media_dir / audio_filename(qh_id)
                if not (args.reuse_audio and audio_path.exists()):
                    audio_path = build_exercise_audio(qh_id, ayahs, media_dir)
            except (MediaProcessingError, FileNotFoundError, ValueError) as exc:
                skipped.append((qh_id, f"audio generation failed: {exc}"))
                continue
            # Keep the complete media tag on the note. Anki's media checker
            # cannot resolve src="{{Field}}" references constructed in templates.
            audio_tag = f'<audio controls preload="auto" src="{audio_path.name}"></audio>'
            package_media.append(str(audio_path))

        card_data_json = json.dumps(
            {
                "ayahs": [
                    {"surah": ayah["surah"], "number": ayah["number"], "page": ayah["page"],
                     "text": ayah["text"]} for ayah in ayahs
                ],
                "timeline": build_timeline(ayahs),
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        note = genanki.Note(
            model=model,
            fields=[str(qh_id), qd.surah_name(qd.primary_surah_for_qh(qh_id)), card_data_json,
                    mushaf_json, audio_tag],
            guid=genanki.guid_for("quran-qh", qh_id),
        )
        deck.add_note(note)
        generated.append(qh_id)

    if not generated:
        print("No cumulative recitation cards could be generated.")
        sys.exit(1)
    package = genanki.Package(deck)
    package.media_files = package_media
    package.write_to_file(str(args.out))
    print(f"Generated {len(generated)} cumulative recitation card(s) -> {args.out}")
    if skipped:
        print(f"Skipped {len(skipped)} QH id(s):")
        for qh_id, reason in skipped[:10]:
            print(f"  QH {qh_id}: {reason}")


if __name__ == "__main__":
    main()
