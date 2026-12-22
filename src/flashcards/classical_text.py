"""Generate ordered, source-preserving Anki cards from CTS passages."""
from __future__ import annotations

import base64
import hashlib
import html
import json
from pathlib import Path
from typing import Callable

from .cts import CtsEdition, CtsPassage, PassageReference, PassageUrn, SCAIFE_READER
from .ports import Anki, SpeechSynthesizer, Translator
from .text import split_sentences

MODEL_NAME = "CTS Classical Reading"


def _ensure_model(anki: AnkiConnect) -> None:
    if MODEL_NAME in anki.invoke("modelNames"):
        return
    fields = [
        "Source", "Translation", "Audio", "Author", "Work", "Edition",
        "Citation", "CTSURN", "SourceURL", "CardID",
    ]
    anki.invoke(
        "createModel",
        modelName=MODEL_NAME,
        inOrderFields=fields,
        css=(
            ".card{font-family:serif;font-size:25px;line-height:1.55;text-align:left}"
            ".meta{font:13px sans-serif;color:#777;margin-top:1rem}"
            ".translation{margin-top:1rem}"
        ),
        isCloze=False,
        cardTemplates=[{
            "Name": "CTS Passage",
            "Front": "<div>{{Source}}</div><div>{{Audio}}</div><div class=meta>{{Author}}, {{Work}} {{Citation}}</div>",
            "Back": "{{FrontSide}}<hr><div class=translation>{{Translation}}</div>"
                    "<div class=meta>{{Edition}}<br><a href='{{SourceURL}}'>{{CTSURN}}</a></div>",
        }],
    )


def _units(passages: tuple[CtsPassage, ...]) -> list[CtsPassage]:
    output = []
    for passage in passages:
        sentences = split_sentences(passage.text)
        if len(sentences) <= 1:
            output.append(passage)
        else:
            for sentence in sentences:
                suffix = PassageReference(f"{passage.reference}.{sentence.position}")
                output.append(CtsPassage(
                    suffix, sentence.text, PassageUrn(f"{passage.urn}.{sentence.position}")
                ))
    return output


def generate_cts_cards(
    edition: CtsEdition,
    passages: tuple[CtsPassage, ...],
    *,
    deck: str,
    translate_to: str = "en",
    cache_path: Path | None = None,
    delay: float = 0.25,
    anki: Anki,
    translator: Translator,
    synthesizer: SpeechSynthesizer,
    sleep: Callable[[float], None],
) -> dict[str, int]:
    units = _units(passages)
    if not units:
        raise ValueError("CTS passage contains no card text")
    language = edition.language or ("grc" if ":greekLit:" in str(edition.edition_urn) else "la")
    cache_path = cache_path or Path("data/cts/cards") / (
        hashlib.sha256(f"{edition.edition_urn}:{passages[0].reference}".encode()).hexdigest()[:20] + ".json"
    )
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {
        "edition_urn": str(edition.edition_urn), "translate_to": translate_to, "cards": {},
    }
    if cache.get("edition_urn") != str(edition.edition_urn) or cache.get("translate_to") != translate_to:
        raise ValueError("CTS edition or translation language changed; use a new cache file")
    _ensure_model(anki)
    anki.invoke("createDeck", deck=deck)
    audio_dir = cache_path.parent / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    created = updated = 0
    try:
        for unit in units:
            card_id = "cts-" + hashlib.sha256(str(unit.urn).encode()).hexdigest()[:24]
            saved = cache["cards"].setdefault(card_id, {})
            translation = saved.get("translation")
            if not translation:
                translation = translator.translate(unit.text, language, translate_to)
                saved["translation"] = translation
                cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                sleep(delay)
            filename = f"{card_id}.wav"
            audio_path = audio_dir / filename
            if not audio_path.exists():
                synthesizer.synthesize(unit.text, language, audio_path)
                sleep(delay)
            stored = anki.invoke(
                "storeMediaFile", filename=filename,
                data=base64.b64encode(audio_path.read_bytes()).decode(),
            )
            source_url = f"{SCAIFE_READER}/{unit.urn}/"
            fields = {
                "Source": html.escape(unit.text), "Translation": html.escape(translation),
                "Audio": f"[sound:{stored}]", "Author": html.escape(edition.author),
                "Work": html.escape(edition.work), "Edition": html.escape(edition.description or edition.edition),
                "Citation": html.escape(str(unit.reference)), "CTSURN": html.escape(str(unit.urn)),
                "SourceURL": html.escape(source_url), "CardID": card_id,
            }
            existing = anki.invoke("findNotes", query=f'CardID:{card_id}')
            if existing:
                anki.invoke("updateNoteFields", note={"id": existing[0], "fields": fields})
                updated += 1
            else:
                anki.invoke("addNote", note={
                    "deckName": deck, "modelName": MODEL_NAME, "fields": fields,
                    "options": {"allowDuplicate": False},
                    "tags": ["generated::cts", f"language::{language}", f"author::{edition.author_slug}"],
                })
                created += 1
    finally:
        if hasattr(synthesizer, "close"):
            synthesizer.close()
    return {"passages": len(units), "created": created, "updated": updated}
