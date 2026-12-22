"""Perseus HTTP adapter implementing the CTS source contract."""
from __future__ import annotations

import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from .cts import CtsEdition, CtsPassage, EditionUrn, PassageReference, WorkUrn, slug

PERSEUS_CTS_ENDPOINT = "https://www.perseus.tufts.edu/hopper/CTS"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


class CtsRepositoryError(RuntimeError):
    """The remote CTS inventory or passage service could not satisfy a request."""


@dataclass(frozen=True, slots=True)
class CtsRepositoryConfig:
    endpoint: str = PERSEUS_CTS_ENDPOINT
    cache: Path = Path("data/cts/perseus-capabilities.xml")
    timeout_seconds: float = 60


def _local(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


def _text(element: ET.Element | None) -> str:
    return " ".join("".join(element.itertext()).split()) if element is not None else ""


class PerseusCtsRepository:
    def __init__(self, config: CtsRepositoryConfig) -> None:
        self._config = config

    def _request(self, request: str, **parameters: str) -> bytes:
        query = urllib.parse.urlencode({"request": request, **parameters})
        try:
            with urllib.request.urlopen(
                f"{self._config.endpoint}?{query}", timeout=self._config.timeout_seconds
            ) as response:
                return response.read()
        except (OSError, urllib.error.URLError) as exc:
            raise CtsRepositoryError(f"Perseus CTS {request} request failed") from exc

    def capabilities(self, refresh: bool = False) -> bytes:
        if self._config.cache.exists() and not refresh:
            return self._config.cache.read_bytes()
        payload = self._request("GetCapabilities")
        self._config.cache.parent.mkdir(parents=True, exist_ok=True)
        self._config.cache.write_bytes(payload)
        return payload

    def editions(self, refresh: bool = False) -> tuple[CtsEdition, ...]:
        try:
            root = ET.fromstring(self.capabilities(refresh))
        except ET.ParseError as exc:
            raise CtsRepositoryError("Perseus returned an invalid CTS inventory") from exc
        output = []
        for group in (node for node in root.iter() if _local(node) == "textgroup"):
            group_name = next((_text(node) for node in group if _local(node) == "groupname"), "")
            for work in (node for node in group if _local(node) == "work"):
                output.extend(self._work_editions(group_name, work))
        return tuple(sorted(output, key=lambda item: (item.author, item.work, str(item.edition_urn))))

    def _work_editions(self, author: str, work: ET.Element) -> list[CtsEdition]:
        title = next((_text(node) for node in work if _local(node) == "title"), "")
        language = work.attrib.get(XML_LANG, "")
        output = []
        for edition in (node for node in work if _local(node) == "edition"):
            urn = edition.attrib.get("urn")
            work_urn = work.attrib.get("urn")
            if not urn or not work_urn:
                continue
            label = next((_text(node) for node in edition if _local(node) == "label"), title)
            description = next((_text(node) for node in edition if _local(node) == "description"), "")
            online = next((node for node in edition if _local(node) == "online"), None)
            citations = tuple(
                node.attrib["label"] for node in (online.iter() if online is not None else ())
                if _local(node) == "citation" and node.attrib.get("label")
            )
            output.append(CtsEdition(
                author, slug(author), title, slug(title), language, WorkUrn(work_urn), EditionUrn(urn),
                label, description, citations,
            ))
        return output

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
        return sorted(
            matches,
            key=lambda item: (
                not str(item.edition_urn).endswith(("grc1", "lat1")), str(item.edition_urn)
            ),
        )[0]

    def edition(self, urn: EditionUrn, refresh: bool = False) -> CtsEdition:
        try:
            return next(item for item in self.editions(refresh) if item.edition_urn == urn)
        except StopIteration as exc:
            raise ValueError(f"CTS edition is not present in the inventory: {urn}") from exc

    def passage(self, edition_urn: EditionUrn, passage: PassageReference) -> tuple[CtsPassage, ...]:
        if "-" not in passage.value:
            return self._single_passage(edition_urn, passage)
        start, end = (PassageReference(value) for value in passage.value.split("-", 1))
        level = max(start.value.count("."), end.value.count(".")) + 1
        root = self._xml_request("GetValidReff", urn=str(edition_urn), level=str(level))
        references = [
            PassageReference(_text(node).split(f"{edition_urn}:", 1)[-1])
            for node in root.iter() if _local(node) == "urn" and _text(node)
        ]
        try:
            selected = references[references.index(start):references.index(end) + 1]
        except ValueError as exc:
            raise ValueError(f"CTS range is not valid for this edition: {passage}") from exc
        return tuple(
            item for reference in selected for item in self._single_passage(edition_urn, reference)
        )

    def _xml_request(self, request: str, **parameters: str) -> ET.Element:
        try:
            return ET.fromstring(self._request(request, **parameters))
        except ET.ParseError as exc:
            raise CtsRepositoryError(f"Perseus returned invalid XML for {request}") from exc

    def _single_passage(
        self, edition_urn: EditionUrn, reference: PassageReference
    ) -> tuple[CtsPassage, ...]:
        passage_urn = edition_urn.passage(reference)
        root = self._xml_request("GetPassage", urn=str(passage_urn))
        error = next((node for node in root.iter() if _local(node) in {"CTSError", "error"}), None)
        if error is not None:
            raise ValueError(_text(error) or f"CTS rejected passage {passage_urn}")
        body = next((node for node in root.iter() if _local(node) == "body"), None)
        if body is None:
            raise ValueError(f"CTS returned no text for {passage_urn}")
        leaves = [
            node for node in body.iter()
            if _local(node) in {"l", "p", "s", "seg", "cite", "div"}
            and not any(_local(child) in {"l", "p", "s", "seg", "cite", "div"} for child in node)
            and _text(node)
        ] or [body]
        output = []
        for index, node in enumerate(leaves, start=1):
            value = node.attrib.get("n") or (
                reference.value if len(leaves) == 1 else f"{reference.value}.{index}"
            )
            item_reference = PassageReference(value)
            output.append(CtsPassage(item_reference, _text(node), edition_urn.passage(item_reference)))
        return tuple(output)
