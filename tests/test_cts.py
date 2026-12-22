from __future__ import annotations

from pathlib import Path

from flashcards.classical_text import generate_cts_cards
from flashcards.cts import CtsEdition, CtsPassage, EditionUrn, PassageReference, PassageUrn, WorkUrn
from flashcards.cts_repository import CtsRepositoryConfig, PerseusCtsRepository


CAPABILITIES = b'''<?xml version="1.0"?>
<TextInventory xmlns="http://chs.harvard.edu/xmlns/cts3/ti">
  <textgroup urn="urn:cts:greekLit:tlg0012">
    <groupname xml:lang="eng">Homer</groupname>
    <work urn="urn:cts:greekLit:tlg0012.tlg001" xml:lang="grc">
      <title xml:lang="eng">Iliad</title>
      <edition urn="urn:cts:greekLit:tlg0012.tlg001.perseus-grc1">
        <label>Iliad</label><description>Monro and Allen edition</description>
        <online><citation label="book"><citation label="line"/></citation></online>
      </edition>
    </work>
  </textgroup>
</TextInventory>'''

PASSAGE = b'''<cts:GetPassage xmlns:cts="http://chs.harvard.edu/xmlns/cts3"
 xmlns:tei="http://www.tei-c.org/ns/1.0"><cts:reply><tei:TEI><tei:text><tei:body>
 <tei:l n="1.1">mu=nin a)/eide qea/</tei:l><tei:l n="1.2">Phlhi+a/dew A)xilh=os</tei:l>
</tei:body></tei:text></tei:TEI></cts:reply></cts:GetPassage>'''

REFERENCES = b'''<GetValidReff xmlns="http://chs.harvard.edu/xmlns/cts3/ti"><reply><reff>
<urn>urn:cts:greekLit:tlg0012.tlg001.perseus-grc1:1.1</urn>
<urn>urn:cts:greekLit:tlg0012.tlg001.perseus-grc1:1.2</urn>
</reff></reply></GetValidReff>'''


class FakeRepository(PerseusCtsRepository):
    def _request(self, request: str, **parameters: str) -> bytes:
        if request == "GetCapabilities":
            return CAPABILITIES
        if request == "GetValidReff":
            return REFERENCES
        reference = parameters["urn"].rsplit(":", 1)[-1]
        return f'''<cts:GetPassage xmlns:cts="http://chs.harvard.edu/xmlns/cts3"
 xmlns:tei="http://www.tei-c.org/ns/1.0"><cts:reply><tei:TEI><tei:text><tei:body>
 <tei:l n="{reference}">text for {reference}</tei:l>
</tei:body></tei:text></tei:TEI></cts:reply></cts:GetPassage>'''.encode()


class FakeAnki:
    def __init__(self):
        self.calls = []

    def invoke(self, action, **params):
        self.calls.append((action, params))
        return {
            "modelNames": [], "storeMediaFile": params.get("filename", ""),
            "findNotes": [], "addNote": 1, "createDeck": None, "createModel": None,
        }.get(action)


class FakeTranslator:
    def translate(self, text, source, target):
        return f"translated {text}"


class FakeSynthesizer:
    def synthesize(self, text, language, output):
        output.write_bytes(b"audio")

    def close(self):
        pass


def test_inventory_resolves_friendly_names_and_preserves_urns(tmp_path: Path) -> None:
    repository = FakeRepository(CtsRepositoryConfig(cache=tmp_path / "capabilities.xml"))
    assert repository.authors() == (("homer", "Homer"),)
    edition = repository.resolve("Homer", "Iliad")
    assert str(edition.edition_urn) == "urn:cts:greekLit:tlg0012.tlg001.perseus-grc1"
    assert edition.citation_scheme == ("book", "line")
    assert [str(item.reference) for item in repository.passage(
        edition.edition_urn, PassageReference("1.1-1.2")
    )] == [
        "1.1", "1.2"
    ]


def test_semantic_identifiers_reject_malformed_boundary_input() -> None:
    for value_type, invalid in (
        (WorkUrn, ""),
        (WorkUrn, "urn:cts:greekLit:tlg0012.tlg001.perseus-grc1"),
        (EditionUrn, "urn:cts:greekLit:tlg0012.tlg001"),
        (PassageUrn, "urn:cts:greekLit:tlg0012.tlg001.perseus-grc1"),
    ):
        try:
            value_type(invalid)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted malformed CTS URN: {invalid!r}")
    try:
        PassageReference("1.1:bad")
    except ValueError:
        pass
    else:
        raise AssertionError("accepted malformed passage reference")


def test_cts_cards_include_citation_source_and_stable_urn(tmp_path: Path) -> None:
    edition = CtsEdition(
        "Homer", "homer", "Iliad", "iliad", "grc",
        WorkUrn("urn:cts:greekLit:tlg0012.tlg001"),
        EditionUrn("urn:cts:greekLit:tlg0012.tlg001.perseus-grc1"),
        "Iliad", "Monro and Allen", ("book", "line"),
    )
    passage = CtsPassage(
        PassageReference("1.1"), "mu=nin a)/eide qea/",
        PassageUrn(f"{edition.edition_urn}:1.1"),
    )
    anki = FakeAnki()
    result = generate_cts_cards(
        edition, (passage,), deck="Greek::Homer", cache_path=tmp_path / "cards.json",
        delay=0, anki=anki, translator=FakeTranslator(), synthesizer=FakeSynthesizer(),
        sleep=lambda _delay: None,
    )
    assert result == {"passages": 1, "created": 1, "updated": 0}
    note = next(params["note"] for action, params in anki.calls if action == "addNote")
    assert note["fields"]["CTSURN"].endswith(":1.1")
    assert note["fields"]["Citation"] == "1.1"
    assert "scaife.perseus.org/reader" in note["fields"]["SourceURL"]
