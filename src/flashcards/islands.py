from __future__ import annotations

import base64
import hashlib
import html
import json
import re
import time
from pathlib import Path
from typing import Any

from .adapters import AnkiConnect, GoogleTTS, GoogleTranslate, MicrosoftTTS
from .text import split_sentences


MODEL_NAME = "Productive Island Sentence Audio"


def _safe_model_name(source_language: str, target_language: str) -> str:
    return f"{MODEL_NAME} ({source_language}-{target_language})"


def _ensure_model(anki: AnkiConnect, source_language: str, target_language: str) -> None:
    name = _safe_model_name(source_language, target_language)
    if name in anki.invoke("modelNames"):
        return
    anki.invoke(
        "createModel",
        modelName=name,
        inOrderFields=[
            "English",
            "Translation",
            "Audio",
            "SentenceID",
            "Position",
            "Island",
            "SourceFile",
        ],
        css=(
            ".card { font-family: sans-serif; font-size: 24px; text-align: center; "
            "line-height: 1.5; }"
            ".translation { margin-top: 1rem; }"
            ".audio { margin-top: 1rem; }"
            ".position { color: #888; font-size: 12px; margin-top: 1rem; }"
        ),
        isCloze=False,
        cardTemplates=[
            {
                "Name": "Produce Sentence",
                "Front": f'<div lang="{html.escape(source_language)}">{{{{English}}}}</div>',
                "Back": (
                    "{{FrontSide}}<hr>"
                    f'<div class="translation" lang="{html.escape(target_language)}">'
                    "{{Translation}}</div>"
                    '<div class="audio">{{Audio}}</div>'
                    '<div class="position">{{Island}} · {{Position}}</div>'
                ),
            }
        ],
    )


def _island_title(source: Path) -> str:
    title = re.sub(r"^\d+[\s._-]*", "", source.stem)
    title = re.sub(r"[_-]+", " ", title).strip()
    return title or source.stem


def _source_files(source: Path) -> tuple[Path, ...]:
    if source.is_file():
        return (source,)
    if source.is_dir():
        files = tuple(sorted(path for path in source.iterdir() if path.suffix.casefold() == ".txt"))
        if files:
            return files
        raise ValueError(f"island directory contains no .txt files: {source}")
    raise FileNotFoundError(source)


def generate_island_cards(
    source: Path,
    *,
    language: str,
    deck: str,
    source_language: str = "en",
    audio_provider: str = "google",
    microsoft_voice: str | None = None,
    cache_root: Path | None = None,
    delay: float = 0.25,
    anki: AnkiConnect | None = None,
    translator: Any | None = None,
    synthesizer: Any | None = None,
) -> dict[str, int]:
    files = _source_files(source)
    if audio_provider not in {"google", "microsoft"}:
        raise ValueError(f"unsupported island audio provider: {audio_provider}")
    anki = anki or AnkiConnect()
    translator = translator or GoogleTranslate()
    if synthesizer is None:
        synthesizer = MicrosoftTTS(microsoft_voice) if audio_provider == "microsoft" else GoogleTTS()
    cache_root = cache_root or Path("data/islands") / language
    cache_root.mkdir(parents=True, exist_ok=True)
    media_dir = cache_root / "audio"
    media_dir.mkdir(parents=True, exist_ok=True)
    _ensure_model(anki, source_language, language)
    anki.invoke("createDeck", deck=deck)

    totals = {"islands": len(files), "sentences": 0, "created": 0, "updated": 0}
    try:
        for island_number, path in enumerate(files, 1):
            source_bytes = path.read_bytes()
            source_hash = hashlib.sha256(source_bytes).hexdigest()
            sentences = split_sentences(source_bytes.decode("utf-8-sig"))
            if not sentences:
                raise ValueError(f"island contains no sentences: {path}")
            title = _island_title(path)
            subdeck = f"{deck}::{island_number:03d} {title}"
            anki.invoke("createDeck", deck=subdeck)
            cache_path = cache_root / f"{path.stem}.json"
            cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {
                "schema_version": 1,
                "source_sha256": source_hash,
                "source_language": source_language,
                "target_language": language,
                "audio_provider": audio_provider,
                "microsoft_voice": microsoft_voice,
                "sentences": {},
            }
            expected = (source_hash, source_language, language, audio_provider, microsoft_voice)
            actual = (
                cache.get("source_sha256"),
                cache.get("source_language"),
                cache.get("target_language"),
                cache.get("audio_provider"),
                cache.get("microsoft_voice"),
            )
            if actual != expected:
                raise ValueError(f"island or provider settings changed; remove or rename {cache_path}")

            width = len(str(len(sentences)))
            totals["sentences"] += len(sentences)
            for sentence in sentences:
                print(
                    f"\r{title}: sentence {sentence.position}/{len(sentences)}",
                    end="",
                    flush=True,
                )
                identity = hashlib.sha256(
                    f"{source_hash}\0{sentence.position}\0{sentence.text}\0{language}".encode()
                ).hexdigest()[:24]
                sentence_id = f"island-{identity}"
                saved = cache["sentences"].setdefault(sentence_id, {})
                translation = saved.get("translation")
                if not translation:
                    translation = translator.translate(sentence.text, source_language, language)
                    saved["translation"] = translation
                    cache_path.write_text(
                        json.dumps(cache, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8",
                    )
                    time.sleep(delay)
                filename = f"island_{language}_{identity}.mp3"
                audio_path = media_dir / filename
                if not audio_path.exists():
                    synthesizer.synthesize(translation, language, audio_path)
                    time.sleep(delay)
                stored = anki.invoke(
                    "storeMediaFile",
                    filename=filename,
                    data=base64.b64encode(audio_path.read_bytes()).decode(),
                )
                fields = {
                    "English": html.escape(sentence.text),
                    "Translation": html.escape(translation),
                    "Audio": f"[sound:{stored}]",
                    "SentenceID": sentence_id,
                    "Position": str(sentence.position).zfill(width),
                    "Island": html.escape(title),
                    "SourceFile": path.name,
                }
                existing = anki.invoke("findNotes", query=f'SentenceID:{sentence_id}')
                if existing:
                    anki.invoke("updateNoteFields", note={"id": existing[0], "fields": fields})
                    totals["updated"] += 1
                    continue
                note = {
                    "deckName": subdeck,
                    "modelName": _safe_model_name(source_language, language),
                    "fields": fields,
                    "options": {"allowDuplicate": True},
                    "tags": [
                        "generated::island",
                        f"language::{language}",
                        f"island::{path.stem}",
                    ],
                }
                eligibility = anki.invoke("canAddNotesWithErrorDetail", notes=[note])[0]
                if not eligibility["canAdd"]:
                    raise RuntimeError(
                        f"Anki cannot create {path.name} sentence {sentence.position}: "
                        f"{eligibility['error']}"
                    )
                anki.invoke("addNote", note=note)
                totals["created"] += 1
    finally:
        if hasattr(synthesizer, "close"):
            synthesizer.close()
    print()
    return totals
