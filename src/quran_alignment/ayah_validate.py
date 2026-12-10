"""Validate and promote direct ayah-level Quran alignment artifacts."""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path


def validate_ayah_artifact(data: dict) -> list[str]:
    errors = []
    ayahs = data.get("ayahs", [])
    if not ayahs:
        return ["artifact contains no ayahs"]
    duration = float(data.get("audio_duration_ms", 0))
    expected_count = int(data.get("expected_ayah_count", 0))
    actual_numbers = [int(ayah["ayah"]) for ayah in ayahs if int(ayah["ayah"]) > 0]
    if expected_count and actual_numbers != list(range(1, expected_count + 1)):
        errors.append(
            f"expected every ayah 1–{expected_count}, got {actual_numbers[:3]}…{actual_numbers[-3:]}"
        )
    if int(ayahs[0]["ayah"]) == 0 and not data.get("includes_bismillah"):
        errors.append("artifact contains ayah 0 but includes_bismillah is false")
    if float(ayahs[0]["start_ms"]) != 0:
        errors.append("first segment must begin at 0 ms")
    for index, ayah in enumerate(ayahs):
        start, end = float(ayah["start_ms"]), float(ayah["end_ms"])
        if start < 0 or end <= start:
            errors.append(f"invalid interval for ayah {ayah['ayah']}: {start}–{end}")
        if index and start != float(ayahs[index - 1]["end_ms"]):
            errors.append(f"non-contiguous boundary before ayah {ayah['ayah']}")
    if duration and float(ayahs[-1]["end_ms"]) > duration + 1:
        errors.append("last ayah extends beyond the audio duration")
    if duration and abs(float(ayahs[-1]["end_ms"]) - duration) > 1:
        errors.append("last ayah must end at the audio duration")
    return errors


def validate_and_promote(
    surah_number: int,
    aligned_dir: Path = Path("data/output/ayah_aligned"),
    verified_dir: Path = Path("data/output/ayah_verified"),
) -> Path:
    name = f"{surah_number:03d}_ayahs.json"
    source = aligned_dir / name
    data = json.loads(source.read_text(encoding="utf-8"))
    errors = validate_ayah_artifact(data)
    if errors:
        raise ValueError("; ".join(errors))
    verified_dir.mkdir(parents=True, exist_ok=True)
    destination = verified_dir / name
    shutil.copy2(source, destination)
    return destination


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--surah", type=int, required=True)
    parser.add_argument("--aligned-dir", type=Path, default=Path("data/output/ayah_aligned"))
    parser.add_argument("--verified-dir", type=Path, default=Path("data/output/ayah_verified"))
    args = parser.parse_args(argv)
    print(validate_and_promote(args.surah, args.aligned_dir, args.verified_dir))


if __name__ == "__main__":
    main()
