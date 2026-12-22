from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="flashcards", description="Batch-create flashcards from media, subtitles, and specialist sources."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    media = commands.add_parser("media", help="extract a timed artifact from media")
    media.add_argument("args", nargs=argparse.REMAINDER)

    subtitles = commands.add_parser("subtitles", help="translate and publish subtitle cards")
    subtitles.add_argument("path", type=Path)
    subtitles.add_argument("--format", choices=("srt", "ass"))
    subtitles.add_argument("--deck", required=True)
    subtitles.add_argument("--language", default="ja")
    subtitles.add_argument("--translate-to", default="en")
    subtitles.add_argument("--style", action="append")
    subtitles.add_argument("--cache", type=Path)
    subtitles.add_argument("--delay", type=float, default=0.25)

    text = commands.add_parser("text", help="create ordered sentence cards from UTF-8 text")
    text.add_argument("path", type=Path)
    text.add_argument("--language", required=True)
    text.add_argument("--translate-to", default="en")
    text.add_argument("--deck", required=True)
    text.add_argument("--audio", choices=("google", "microsoft", "mms"), default="google")
    text.add_argument("--voice")
    text.add_argument("--cache", type=Path)
    text.add_argument("--delay", type=float, default=0.25)

    islands = commands.add_parser(
        "islands", help="translate English islands into productive sentence subdecks"
    )
    islands.add_argument("path", type=Path, help="an island .txt file or directory of .txt files")
    islands.add_argument("--language", required=True, help="target language for translation and audio")
    islands.add_argument("--source-language", default="en")
    islands.add_argument("--deck", required=True, help="parent deck; each island becomes a subdeck")
    islands.add_argument("--audio", choices=("google", "microsoft"), default="google")
    islands.add_argument("--voice")
    islands.add_argument("--cache", type=Path, help="cache directory")
    islands.add_argument("--delay", type=float, default=0.25)

    classical = commands.add_parser("classical", help="classical corpus card workflows")
    classical_commands = classical.add_subparsers(dest="classical_command", required=True)
    authors = classical_commands.add_parser("authors", help="list authors in the cached Perseus CTS inventory")
    authors.add_argument("--refresh", action="store_true")
    works = classical_commands.add_parser("works", help="list CTS works and editions for an author")
    works.add_argument("--author", required=True)
    works.add_argument("--refresh", action="store_true")
    classical_text = classical_commands.add_parser("text", help="generate ordered cards from a CTS passage")
    classical_text.add_argument("--urn", help="edition-level CTS URN")
    classical_text.add_argument("--author", help="friendly author name, used with --work")
    classical_text.add_argument("--work", help="friendly work title, used with --author")
    classical_text.add_argument("--passage", required=True, help="work-specific citation or range")
    classical_text.add_argument("--deck", required=True)
    classical_text.add_argument("--translate-to", default="en")
    classical_text.add_argument("--cache", type=Path)
    classical_text.add_argument("--refresh", action="store_true")
    migrate = classical_commands.add_parser("migrate")
    migrate.add_argument("--corpora", type=Path, default=Path("data/classical_cloze/corpora"))
    migrate.add_argument(
        "--archive", type=Path,
        default=Path("data/classical_cloze/archive/migrated-originals.json"),
    )
    migrate.add_argument("--tempo", type=float, default=0.8)
    migrate.add_argument("--online-single-words", action="store_true")
    audio = classical_commands.add_parser("repair-audio")
    audio.add_argument("--tempo", type=float, default=0.8)

    quran = commands.add_parser("quran", help="Quran alignment and memorization cards")
    quran_commands = quran.add_subparsers(dest="quran_command", required=True)
    align = quran_commands.add_parser("align")
    align_group = align.add_mutually_exclusive_group(required=True)
    align_group.add_argument("--surahs", nargs="+", type=int)
    align_group.add_argument("--all", action="store_true")
    align.add_argument("--device", choices=("cuda", "cpu"), default="cuda")
    align.add_argument("--strategy", choices=("ayah", "word"), default="ayah")
    export = quran_commands.add_parser("export")
    export.add_argument("--out", type=Path)
    export.add_argument("--qh-start", type=int, default=1)
    export.add_argument("--qh-end", type=int, default=240)
    export.add_argument("--deck-name", default="Quran::Quarter-Hizb Memorization")
    export.add_argument("--no-audio", action="store_true")

    return parser


def main(argv: Sequence[str] | None = None) -> None:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command == "media":
        from .import_media import main as import_media

        import_media(args.args)
        return
    if args.command == "classical":
        if args.classical_command in {"authors", "works"}:
            from .cts_repository import CtsRepositoryConfig, PerseusCtsRepository

            repository = PerseusCtsRepository(CtsRepositoryConfig())
            if args.classical_command == "authors":
                print(json.dumps([
                    {"slug": author_slug, "author": author}
                    for author_slug, author in repository.authors(args.refresh)
                ], ensure_ascii=False))
            else:
                print(json.dumps([
                    {
                        "author": item.author, "work": item.work, "work_slug": item.work_slug,
                        "language": item.language, "edition": item.edition,
                        "edition_urn": str(item.edition_urn),
                        "citation_scheme": item.citation_scheme,
                    }
                    for item in repository.works(args.author, args.refresh)
                ], ensure_ascii=False))
            return
        if args.classical_command == "text":
            import time

            from .adapters import AnkiConnect, GoogleTranslate
            from .classical_text import generate_cts_cards
            from .cts import EditionUrn, PassageReference
            from .cts_repository import CtsRepositoryConfig, PerseusCtsRepository
            from .text import MmsTTS

            if not args.urn and not (args.author and args.work):
                parser.error("classical text requires --urn or both --author and --work")
            repository = PerseusCtsRepository(CtsRepositoryConfig())
            edition = (
                repository.edition(EditionUrn(args.urn), args.refresh)
                if args.urn else repository.resolve(args.author, args.work, args.refresh)
            )
            passages = repository.passage(edition.edition_urn, PassageReference(args.passage))
            print(json.dumps(generate_cts_cards(
                edition, passages, deck=args.deck, translate_to=args.translate_to,
                cache_path=args.cache, anki=AnkiConnect(), translator=GoogleTranslate(),
                synthesizer=MmsTTS(), sleep=time.sleep,
            )))
            return
        from .recipes.classical import ClassicalMigration

        recipe = ClassicalMigration(
            corpus_root=getattr(args, "corpora", Path("data/classical_cloze/corpora")),
            archive=getattr(
                args, "archive", Path("data/classical_cloze/archive/migrated-originals.json")
            ),
            tempo=args.tempo,
            online_single_words=getattr(args, "online_single_words", False),
        )
        result = recipe.apply() if args.classical_command == "migrate" else recipe.repair_audio()
        print(json.dumps(result))
        return
    if args.command == "quran":
        from .recipes import QuranAlignment, QuranDeck

        if args.quran_command == "align":
            surahs = tuple(range(1, 115)) if args.all else tuple(args.surahs)
            result = QuranAlignment(surahs, args.device, strategy=args.strategy).apply()
            print(json.dumps(result))
            if result["failed"]:
                raise SystemExit(1)
        else:
            QuranDeck(
                output=args.out,
                qh_start=args.qh_start,
                qh_end=args.qh_end,
                deck_name=args.deck_name,
                audio=not args.no_audio,
            ).apply()
        return
    if args.command == "text":
        from .recipes import TextBook

        result = TextBook(
            source=args.path,
            language=args.language,
            deck=args.deck,
            target_language=args.translate_to,
            audio=args.audio,
            voice=args.voice,
            cache=args.cache,
            delay=args.delay,
        ).apply()
        print(json.dumps(result))
        return
    if args.command == "islands":
        from .islands import generate_island_cards

        result = generate_island_cards(
            args.path,
            language=args.language,
            source_language=args.source_language,
            deck=args.deck,
            audio_provider=args.audio,
            microsoft_voice=args.voice,
            cache_root=args.cache,
            delay=args.delay,
        )
        print(json.dumps(result))
        return

    from .recipes import SubtitleBatch

    recipe = SubtitleBatch(
        source=args.path,
        deck=args.deck,
        language=args.language,
        target_language=args.translate_to,
        cache=args.cache,
        delay=args.delay,
        format=args.format,
        styles=tuple(args.style or ()),
    )
    print(json.dumps(recipe.apply()))


if __name__ == "__main__":
    main()
