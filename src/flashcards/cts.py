from __future__ import annotations

import re
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

PERSEUS_CTS_ENDPOINT = "https://www.perseus.tufts.edu/hopper/CTS"
SCAIFE_READER = "https://scaife.perseus.org/reader"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


def slug(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")


def _local(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


def _text(element: ET.Element | None) -> str:
    return " ".join("".join(element.itertext()).split()) if element is not None else ""


@dataclass(frozen=True, slots=True)
class CtsEdition:
    author: str
    author_slug: str
    work: str
    work_slug: str
    language: str
    work_urn: str
    edition_urn: str
    edition: str
    description: str
    citation_scheme: tuple[str, ...]

    @property
    def reader_url(self) -> str:
        return f"{SCAIFE_READER}/{self.edition_urn}/"


@dataclass(frozen=True, slots=True)
class CtsPassage:
    reference: str
    text: str
    urn: str


class CtsRepository:
    def __init__(
        self,
        *,
        endpoint: str = PERSEUS_CTS_ENDPOINT,
        cache: Path = Path("data/cts/perseus-capabilities.xml"),
    ) -> None:
        self.endpoint = endpoint
        self.cache = cache

    def _request(self, request: str, **parameters: str) -> bytes:
        query = urllib.parse.urlencode({"request": request, **parameters})
        with urllib.request.urlopen(f"{self.endpoint}?{query}", timeout=60) as response:
            return response.read()

    def capabilities(self, refresh: bool = False) -> bytes:
        if self.cache.exists() and not refresh:
            return self.cache.read_bytes()
        payload = self._request("GetCapabilities")
        self.cache.parent.mkdir(parents=True, exist_ok=True)
        self.cache.write_bytes(payload)
        return payload

    def editions(self, refresh: bool = False) -> tuple[CtsEdition, ...]:
        root = ET.fromstring(self.capabilities(refresh))
        output = []
        for group in (node for node in root.iter() if _local(node) == "textgroup"):
            group_name = next((_text(node) for node in group if _local(node) == "groupname"), "")
            for work in (node for node in group if _local(node) == "work"):
                title = next((_text(node) for node in work if _local(node) == "title"), "")
                language = work.attrib.get(XML_LANG, "")
                for edition in (node for node in work if _local(node) == "edition"):
                    urn = edition.attrib.get("urn", "")
                    if not urn:
                        continue
                    label = next((_text(node) for node in edition if _local(node) == "label"), title)
                    description = next(
                        (_text(node) for node in edition if _local(node) == "description"), ""
                    )
                    online = next((node for node in edition if _local(node) == "online"), None)
                    citations = tuple(
                        node.attrib.get("label", "")
                        for node in (online.iter() if online is not None else ())
                        if _local(node) == "citation" and node.attrib.get("label")
                    )
                    output.append(CtsEdition(
                        group_name, slug(group_name), title, slug(title), language,
                        work.attrib.get("urn", ""), urn, label, description, citations,
                    ))
        return tuple(sorted(output, key=lambda item: (item.author, item.work, item.edition_urn)))

    def authors(self, refresh: bool = False) -> tuple[tuple[str, str], ...]:
        return tuple(sorted({(item.author_slug, item.author) for item in self.editions(refresh)}))

    def works(self, author: str, refresh: bool = False) -> tuple[CtsEdition, ...]:
        selected = slug(author)
        return tuple(item for item in self.editions(refresh) if item.author_slug == selected)

    def resolve(self, author: str, work: str, refresh: bool = False) -> CtsEdition:
        author_slug, work_slug = slug(author), slug(work)
        matches = [
            item for item in self.editions(refresh)
            if item.author_slug == author_slug and item.work_slug == work_slug
        ]
        if not matches:
            raise ValueError(f"No CTS edition found for {author!r}, {work!r}")
        # Prefer a source-language Perseus edition with the lowest stable URN.
        return sorted(matches, key=lambda item: (not item.edition_urn.endswith(("grc1", "lat1")), item.edition_urn))[0]

    def edition(self, urn: str, refresh: bool = False) -> CtsEdition:
        try:
            return next(item for item in self.editions(refresh) if item.edition_urn == urn)
        except StopIteration as exc:
            raise ValueError(f"CTS edition is not present in the inventory: {urn}") from exc

    def passage(self, edition_urn: str, passage: str) -> tuple[CtsPassage, ...]:
        if "-" in passage:
            start, end = passage.split("-", 1)
            level = max(start.count("."), end.count(".")) + 1
            root = ET.fromstring(self._request("GetValidReff", urn=edition_urn, level=str(level)))
            references = [
                _text(node).split(edition_urn + ":", 1)[-1]
                for node in root.iter() if _local(node) == "urn" and _text(node)
            ]
            try:
                selected = references[references.index(start):references.index(end) + 1]
            except ValueError as exc:
                raise ValueError(f"CTS range is not valid for this edition: {passage}") from exc
            output = []
            for reference in selected:
                output.extend(self._single_passage(edition_urn, reference))
            return tuple(output)
        return self._single_passage(edition_urn, passage)

    def _single_passage(self, edition_urn: str, passage: str) -> tuple[CtsPassage, ...]:
        passage_urn = f"{edition_urn}:{passage}"
        root = ET.fromstring(self._request("GetPassage", urn=passage_urn))
        errors = [node for node in root.iter() if _local(node) in {"CTSError", "error"}]
        if errors:
            raise ValueError(_text(errors[0]) or f"CTS rejected passage {passage_urn}")
        body = next((node for node in root.iter() if _local(node) == "body"), None)
        if body is None:
            raise ValueError(f"CTS returned no text for {passage_urn}")
        leaves = [
            node for node in body.iter()
            if _local(node) in {"l", "p", "s", "seg", "cite", "div"}
            and not any(_local(child) in {"l", "p", "s", "seg", "cite", "div"} for child in node)
            and _text(node)
        ]
        if not leaves:
            leaves = [body]
        output = []
        for index, node in enumerate(leaves, start=1):
            reference = node.attrib.get("n") or (passage if len(leaves) == 1 else f"{passage}.{index}")
            output.append(CtsPassage(reference, _text(node), f"{edition_urn}:{reference}"))
        return tuple(output)
