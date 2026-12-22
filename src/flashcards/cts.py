"""Domain contracts for Canonical Text Services editions and passages."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Protocol

SCAIFE_READER = "https://scaife.perseus.org/reader"
_URN_RE = re.compile(r"^urn:cts:[^:\s]+:([^:\s]+)(?:[:][^:\s]+)?$")
_REFERENCE_RE = re.compile(r"^[^:\s]+$")


def slug(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")


@dataclass(frozen=True, slots=True)
class WorkUrn:
    value: str

    def __post_init__(self) -> None:
        match = _URN_RE.fullmatch(self.value)
        if not match or self.value.count(":") != 3 or len(match.group(1).split(".")) != 2:
            raise ValueError(f"invalid CTS work URN: {self.value!r}")

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True, slots=True)
class EditionUrn:
    value: str

    def __post_init__(self) -> None:
        match = _URN_RE.fullmatch(self.value)
        if not match or self.value.count(":") != 3 or len(match.group(1).split(".")) != 3:
            raise ValueError(f"invalid CTS edition URN: {self.value!r}")

    def passage(self, reference: PassageReference) -> PassageUrn:
        return PassageUrn(f"{self.value}:{reference.value}")

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True, slots=True)
class PassageUrn:
    value: str

    def __post_init__(self) -> None:
        match = _URN_RE.fullmatch(self.value)
        if not match or self.value.count(":") != 4 or len(match.group(1).split(".")) != 3:
            raise ValueError(f"invalid CTS passage URN: {self.value!r}")

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True, slots=True)
class PassageReference:
    value: str

    def __post_init__(self) -> None:
        if not _REFERENCE_RE.fullmatch(self.value):
            raise ValueError(f"invalid CTS passage reference: {self.value!r}")

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True, slots=True)
class CtsEdition:
    author: str
    author_slug: str
    work: str
    work_slug: str
    language: str
    work_urn: WorkUrn
    edition_urn: EditionUrn
    edition: str
    description: str
    citation_scheme: tuple[str, ...]

    @property
    def reader_url(self) -> str:
        return f"{SCAIFE_READER}/{self.edition_urn}/"


@dataclass(frozen=True, slots=True)
class CtsPassage:
    reference: PassageReference
    text: str
    urn: PassageUrn


class CtsSource(Protocol):
    def authors(self, refresh: bool = False) -> tuple[tuple[str, str], ...]: ...
    def works(self, author: str, refresh: bool = False) -> tuple[CtsEdition, ...]: ...
    def resolve(self, author: str, work: str, refresh: bool = False) -> CtsEdition: ...
    def edition(self, urn: EditionUrn, refresh: bool = False) -> CtsEdition: ...
    def passage(self, edition_urn: EditionUrn, passage: PassageReference) -> tuple[CtsPassage, ...]: ...
