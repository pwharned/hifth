"""Directly align known Quran ayah blocks without transcription.

This strategy is intentionally separate from ``align.py``. The word strategy
transcribes first so it can represent repetitions; this strategy sends the
known, ordered canonical ayah text directly through a CTC acoustic model.
"""
from __future__ import annotations

import argparse
import json
import logging
import wave
from pathlib import Path

import numpy as np
import torch
import whisperx
from whisperx.alignment import backtrack, get_trellis, merge_repeats

from .align import DEFAULT_DEVICE, LANGUAGE, SAMPLE_RATE, fetch_uthmani_text, strip_diacritics

log = logging.getLogger(__name__)
DEFAULT_EMISSION_CHUNK_S = 45.0
DEFAULT_SEARCH_RADIUS_S = 30.0
DEFAULT_ALIGNMENT_BLOCK_AYAHS = 20
DEFAULT_ALIGN_MODEL = "rabah2026/wav2vec2-large-xlsr-53-arabic-quran-v_final"


def load_normalized_wav(path: Path) -> np.ndarray:
    """Load the pipeline's 16 kHz mono PCM WAV without invoking ffmpeg."""
    with wave.open(str(path), "rb") as source:
        if source.getframerate() != SAMPLE_RATE or source.getnchannels() != 1:
            raise ValueError(f"Expected {SAMPLE_RATE} Hz mono WAV: {path}")
        if source.getsampwidth() != 2:
            raise ValueError(f"Expected 16-bit PCM WAV: {path}")
        audio = np.frombuffer(source.readframes(source.getnframes()), dtype="<i2")
    return audio.astype(np.float32) / 32768.0


def group_canonical_ayahs(words: list[dict]) -> list[dict]:
    ayahs: list[dict] = []
    for word in words:
        key = (int(word["surah"]), int(word["ayah"]))
        if not ayahs or (ayahs[-1]["surah"], ayahs[-1]["ayah"]) != key:
            ayahs.append({"surah": key[0], "ayah": key[1], "words": []})
        ayahs[-1]["words"].append(word["text"])
    for ayah in ayahs:
        ayah["text"] = " ".join(ayah.pop("words"))
    return ayahs


def alignment_tokens(text: str, dictionary: dict[str, int]) -> np.ndarray:
    normalized = strip_diacritics(text).lower().replace(" ", "|")
    tokens = [dictionary[char] for char in normalized if char in dictionary]
    if not tokens:
        raise ValueError(f"Ayah has no characters supported by the alignment model: {text!r}")
    return np.asarray(tokens, dtype=np.int64)


def _emissions(
    audio: np.ndarray,
    model: torch.nn.Module,
    metadata: dict,
    device: str,
    chunk_seconds: float,
    cache_path: Path | None = None,
) -> np.ndarray:
    if cache_path is not None and cache_path.exists():
        log.info("Emissions  : Loading %s", cache_path)
        return np.load(cache_path)
    chunk_samples = max(SAMPLE_RATE, int(chunk_seconds * SAMPLE_RATE))
    chunks = []
    for offset in range(0, len(audio), chunk_samples):
        waveform = torch.from_numpy(audio[offset:offset + chunk_samples]).unsqueeze(0).to(device)
        if waveform.shape[-1] < 400:
            waveform = torch.nn.functional.pad(waveform, (0, 400 - waveform.shape[-1]))
        with torch.inference_mode():
            if metadata["type"] == "torchaudio":
                logits, _ = model(waveform)
            elif metadata["type"] == "huggingface":
                logits = model(waveform).logits
            else:
                raise ValueError(f"Unsupported alignment model type: {metadata['type']}")
            chunks.append(torch.log_softmax(logits[0], dim=-1).cpu().numpy())
    emissions = np.concatenate(chunks, axis=0)
    if cache_path is not None:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = cache_path.with_suffix(".part.npy")
        np.save(temporary, emissions)
        temporary.replace(cache_path)
        log.info("Emissions  : Cached %s", cache_path)
    return emissions


def align_known_ayahs(
    audio: np.ndarray,
    ayahs: list[dict],
    model: torch.nn.Module,
    metadata: dict,
    device: str,
    emission_chunk_s: float = DEFAULT_EMISSION_CHUNK_S,
    search_radius_s: float = DEFAULT_SEARCH_RADIUS_S,
    block_ayahs: int = DEFAULT_ALIGNMENT_BLOCK_AYAHS,
    emission_cache: Path | None = None,
) -> list[dict]:
    log_probs = _emissions(audio, model, metadata, device, emission_chunk_s, emission_cache)
    dictionary = metadata["dictionary"]
    blank = next((dictionary[name] for name in ("<pad>", "[pad]") if name in dictionary), 0)
    frame_seconds = (len(audio) / SAMPLE_RATE) / len(log_probs)
    def finalize(selected_ayahs: list[dict], aligned_starts: list[tuple[float, float]]) -> list[dict]:
        starts = [max(0.0, item[0]) for item in aligned_starts]
        for previous, following in zip(starts, starts[1:]):
            if following <= previous:
                raise ValueError(
                    f"Non-monotonic ayah-start anchors at {previous:.1f}ms and {following:.1f}ms"
                )
        starts[0] = 0.0
        audio_end_ms = len(audio) / SAMPLE_RATE * 1000
        result = []
        for index, (ayah, aligned) in enumerate(zip(selected_ayahs, aligned_starts)):
            end_ms = starts[index + 1] if index + 1 < len(starts) else audio_end_ms
            result.append({
                "surah": ayah["surah"], "ayah": ayah["ayah"], "text": ayah["text"],
                "start_ms": round(starts[index], 1), "end_ms": round(end_ms, 1),
                "confidence": round(float(aligned[1]), 6),
                "strategy": "canonical_ayah_ctc_blocks",
            })
        return result

    def align_blocks(candidate_ayahs: list[dict]) -> tuple[list[tuple[float, float]], float]:
        per_ayah_tokens = [alignment_tokens(ayah["text"], dictionary).tolist() for ayah in candidate_ayahs]
        candidate_total = sum(len(tokens) for tokens in per_ayah_tokens)
        cumulative_lengths = [0]
        for tokens in per_ayah_tokens:
            cumulative_lengths.append(cumulative_lengths[-1] + len(tokens))
        separator = dictionary.get("|")
        aligned: list[tuple[float, float]] = []
        confidences = []
        duration_s = len(audio) / SAMPLE_RATE
        block_start = 0
        while block_start < len(candidate_ayahs):
            block_end = min(len(candidate_ayahs), block_start + block_ayahs)
            if block_start == 0:
                expected_start = 0.0
            else:
                expected_start = aligned[-1][0] / 1000
            block_duration = (
                (cumulative_lengths[block_end] - cumulative_lengths[block_start])
                / candidate_total * duration_s
            )
            expected_end = expected_start + block_duration
            lo_s = max(0.0, expected_start - search_radius_s)
            hi_s = min(duration_s, expected_end + search_radius_s)
            lo, hi = int(lo_s / frame_seconds), int(hi_s / frame_seconds) + 1
            combined: list[int] = []
            begin_indices = []
            for tokens in per_ayah_tokens[block_start:block_end]:
                if combined and separator is not None:
                    combined.append(separator)
                begin_indices.append(len(combined))
                combined.extend(tokens)
            emission = torch.from_numpy(log_probs[lo:hi])
            path = backtrack(get_trellis(emission, combined, blank), emission, combined, blank)
            if path is None:
                raise ValueError(
                    f"Could not align canonical ayah block "
                    f"{candidate_ayahs[block_start]['ayah']}–{candidate_ayahs[block_end - 1]['ayah']}"
                )
            characters = merge_repeats(path, "x" * len(combined))
            block_aligned = []
            for local_index, begin in enumerate(begin_indices):
                end = begin_indices[local_index + 1] if local_index + 1 < len(begin_indices) else len(characters)
                confidence = float(np.mean([item.score for item in characters[begin:end]]))
                block_aligned.append(((lo + characters[begin].start) * frame_seconds * 1000, confidence))
                confidences.append(confidence)
            aligned.extend(block_aligned if block_start == 0 else block_aligned[1:])
            if block_end == len(candidate_ayahs):
                break
            block_start = block_end - 1
        return aligned, float(np.mean(confidences))

    hypotheses = [(ayahs, *align_blocks(ayahs))]
    if ayahs and ayahs[0]["ayah"] == 0:
        without = ayahs[1:]
        hypotheses.append((without, *align_blocks(without)))
    if len(hypotheses) == 2:
        with_bismillah, without_bismillah = hypotheses
        first_start, first_confidence = with_bismillah[1][0]
        credible_bismillah = (
            first_start <= 10_000
            and first_confidence >= 0.5
            and with_bismillah[2] >= without_bismillah[2] - 0.1
        )
        selected_ayahs, aligned_starts, _ = (
            with_bismillah if credible_bismillah else without_bismillah
        )
    else:
        selected_ayahs, aligned_starts, _ = hypotheses[0]
    return finalize(selected_ayahs, aligned_starts)


def run_ayah_alignment(
    surah_number: int,
    processed_audio_dir: Path = Path("data/processed_audio"),
    text_dir: Path = Path("data/text"),
    output_dir: Path = Path("data/output/ayah_aligned"),
    device: str = DEFAULT_DEVICE,
    emission_chunk_s: float = DEFAULT_EMISSION_CHUNK_S,
    search_radius_s: float = DEFAULT_SEARCH_RADIUS_S,
    block_ayahs: int = DEFAULT_ALIGNMENT_BLOCK_AYAHS,
    align_model: str = DEFAULT_ALIGN_MODEL,
) -> Path:
    padded = f"{surah_number:03d}"
    audio_path = processed_audio_dir / f"{padded}.wav"
    if not audio_path.exists():
        raise FileNotFoundError(f"Normalized WAV not found: {audio_path}")
    canonical = group_canonical_ayahs(fetch_uthmani_text(surah_number, text_dir))
    audio = load_normalized_wav(audio_path)
    model, metadata = whisperx.load_align_model(
        language_code=LANGUAGE, device=device, model_name=align_model
    )
    model_cache_key = align_model.rsplit("/", 1)[-1].replace("-", "_")
    try:
        ayahs = align_known_ayahs(
            audio, canonical, model, metadata, device,
            emission_chunk_s, search_radius_s, block_ayahs,
            output_dir.parent / "ayah_emissions" / f"{padded}_{model_cache_key}.npy",
        )
    finally:
        del model
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    output_dir.mkdir(parents=True, exist_ok=True)
    destination = output_dir / f"{padded}_ayahs.json"
    destination.write_text(json.dumps({
        "surah_number": surah_number,
        "expected_ayah_count": max(ayah["ayah"] for ayah in canonical),
        "audio_duration_ms": round(len(audio) / SAMPLE_RATE * 1000, 1),
        "strategy": "canonical_ayah_ctc_blocks",
        "alignment_model": align_model,
        "includes_bismillah": bool(ayahs and ayahs[0]["ayah"] == 0),
        "ayahs": ayahs,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return destination


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Directly align known Quran ayahs using CTC segmentation")
    parser.add_argument("--surah", type=int, required=True)
    parser.add_argument("--device", choices=("cuda", "cpu"), default=DEFAULT_DEVICE)
    parser.add_argument("--emission-chunk", type=float, default=DEFAULT_EMISSION_CHUNK_S)
    parser.add_argument("--search-radius", type=float, default=DEFAULT_SEARCH_RADIUS_S)
    parser.add_argument("--block-ayahs", type=int, default=DEFAULT_ALIGNMENT_BLOCK_AYAHS)
    parser.add_argument("--align-model", default=DEFAULT_ALIGN_MODEL)
    parser.add_argument("--processed-dir", type=Path, default=Path("data/processed_audio"))
    parser.add_argument("--text-dir", type=Path, default=Path("data/text"))
    parser.add_argument("--output-dir", type=Path, default=Path("data/output/ayah_aligned"))
    args = parser.parse_args(argv)
    print(run_ayah_alignment(
        args.surah, args.processed_dir, args.text_dir, args.output_dir,
        args.device, args.emission_chunk, args.search_radius, args.block_ayahs,
        args.align_model,
    ))


if __name__ == "__main__":
    main()
