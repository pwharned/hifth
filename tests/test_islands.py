from __future__ import annotations

from pathlib import Path

from flashcards.islands import generate_island_cards


class FakeTranslator:
    def translate(self, text, source, target):
        return f"{target}:{text}"


class FakeSynthesizer:
    def synthesize(self, text, language, output: Path):
        output.write_bytes(text.encode())


class FakeAnki:
    def __init__(self):
        self.notes = {}
        self.decks = []
        self.models = []
        self.next_id = 0

    def invoke(self, action, **params):
        if action == "modelNames":
            return [model["modelName"] for model in self.models]
        if action == "createModel":
            self.models.append(params)
            return None
        if action == "createDeck":
            self.decks.append(params["deck"])
            return None
        if action == "storeMediaFile":
            return params["filename"]
        if action == "findNotes":
            sentence_id = params["query"].split("SentenceID:", 1)[1]
            return [
                note_id
                for note_id, note in self.notes.items()
                if note["fields"]["SentenceID"] == sentence_id
            ]
        if action == "canAddNotesWithErrorDetail":
            return [{"canAdd": True, "error": ""}]
        if action == "addNote":
            self.next_id += 1
            self.notes[self.next_id] = params["note"]
            return self.next_id
        if action == "updateNoteFields":
            self.notes[params["note"]["id"]]["fields"].update(params["note"]["fields"])
            return None
        raise AssertionError(action)


def test_island_files_become_ordered_productive_subdecks(tmp_path):
    islands = tmp_path / "islands"
    islands.mkdir()
    (islands / "01_work.txt").write_text("I work at home. I enjoy it.", encoding="utf-8")
    (islands / "02_travel.txt").write_text("I travel by train.", encoding="utf-8")
    anki = FakeAnki()

    result = generate_island_cards(
        islands,
        language="vi",
        deck="Vietnamese::Islands",
        cache_root=tmp_path / "cache",
        delay=0,
        anki=anki,
        translator=FakeTranslator(),
        synthesizer=FakeSynthesizer(),
    )

    assert result == {"islands": 2, "sentences": 3, "created": 3, "updated": 0}
    assert "Vietnamese::Islands::001 work" in anki.decks
    assert "Vietnamese::Islands::002 travel" in anki.decks
    assert [note["fields"]["English"] for note in anki.notes.values()] == [
        "I work at home.",
        "I enjoy it.",
        "I travel by train.",
    ]
    assert [note["fields"]["Translation"] for note in anki.notes.values()] == [
        "vi:I work at home.",
        "vi:I enjoy it.",
        "vi:I travel by train.",
    ]
    template = anki.models[0]["cardTemplates"][0]
    assert "{{English}}" in template["Front"]
    assert "{{Audio}}" not in template["Front"]
    assert "{{Translation}}" in template["Back"]
    assert "{{Audio}}" in template["Back"]
    assert anki.models[0]["isCloze"] is False


def test_island_generation_is_idempotent(tmp_path):
    source = tmp_path / "work.txt"
    source.write_text("I work at home.", encoding="utf-8")
    anki = FakeAnki()
    options = dict(
        language="de",
        deck="German::Islands",
        cache_root=tmp_path / "cache",
        delay=0,
        anki=anki,
        translator=FakeTranslator(),
        synthesizer=FakeSynthesizer(),
    )
    assert generate_island_cards(source, **options)["created"] == 1
    result = generate_island_cards(source, **options)
    assert result["created"] == 0
    assert result["updated"] == 1
    assert len(anki.notes) == 1
