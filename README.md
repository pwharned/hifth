# Hifth Flashcards

Local-first pipelines for Quran memorization, language learning, and classical
text study with Anki.

The repository combines source acquisition, audio processing, alignment,
translation, speech generation, citation preservation, and repeatable Anki
publication. Generated notes use stable identities so a workflow can be rerun
without creating a second copy of the same material.

## Capabilities

| Workflow | Produces |
|---|---|
| [Quran memorization](#quran-memorization) | Page-aware Quarter-Hizb cards using a chosen reciter and the Madinah Mushaf |
| [Subtitles and media](#subtitles-and-media) | Audio-backed sentence cards from subtitle files, films, and recordings |
| [Productive language islands](#productive-language-islands) | Topic-focused source-to-target speaking prompts |
| [Books and plain text](#books-and-plain-text) | Ordered sentence decks with translation and speech |
| [Classical Greek and Latin](#classical-greek-and-latin) | Citable reading decks from CTS editions with generated audio |

## Installation

Requirements vary by workflow:

- Python 3.11 or newer
- `ffmpeg` for audio conversion and clipping
- Anki Desktop with
  [AnkiConnect](https://ankiweb.net/shared/info/2055492159) for workflows that
  publish directly to a collection
- `yt-dlp` when downloading authorized recordings from YouTube

Install the project in editable mode:

```bash
python -m pip install -e .
```

Install optional dependencies as needed:

```bash
# Quran alignment and APKG generation
python -m pip install -e ".[quran,anki]"

# Local speech recognition for media without subtitles
python -m pip install -e ".[asr]"

# Ancient Greek and Latin speech generation
python -m pip install -e ".[classical]"

# Microsoft speech voices
python -m pip install -e ".[microsoft]"
```

Equivalent `uv` commands can use `uv run --extra <name>`.

## Quran memorization

The Quran workflow builds Anki cards around the reciter and printed page layout
used by the learner.

Recordings are aligned directly against the known, ordered Quran text with a
Quran-recitation CTC acoustic model. The canonical flashcard pipeline does not
first ask a transcription model to reconstruct the text. A separate
repetition-aware word alignment strategy remains available for applications
that need word-level timing.

Cards use the 15-line King Fahd Madinah Mushaf with fixed line and word
positions. Each Quarter-Hizb is divided into page-based practice blocks. The
learner can:

- play one selected ayah;
- play from the beginning of the current page block through the selected ayah;
- repeat either of those playback ranges as a toggleable practice loop;
- scrub directly to another ayah;
- play the complete Quarter-Hizb; and
- follow the cumulative Mushaf passage while reciting.

During complete Quarter-Hizb playback, the scrubber follows the current ayah.
The tracked ayah can be replayed in place; playback then pauses at the next ayah
until the learner resumes with the audio control.

Text is hidden during listening and revealed during the learner's recitation.
Pausing playback also reveals the cumulative passage; resuming hides it again.
Existing Quarter-Hizb notes retain their review history when regenerated.

![Quarter-Hizb recitation card showing the Madinah Mushaf page, audio controls, and ayah scrubber](docs/images/quarter-hizb-recitation-card.png)

### Run from a YouTube CSV

Install `yt-dlp` and the Quran dependencies:

```bash
python -m pip install yt-dlp
python -m pip install -e ".[quran,anki]"
```

Create a CSV containing one complete Surah recording per row:

```csv
surah,youtube_url
1,https://www.youtube.com/watch?v=VIDEO_ID_FOR_SURAH_1
2,https://www.youtube.com/watch?v=VIDEO_ID_FOR_SURAH_2
```

See [`docs/quran-youtube-example.csv`](docs/quran-youtube-example.csv) for an
editable example.

Run the complete pipeline:

```bash
scripts/run_quran_pipeline.sh my-surahs.csv --device cuda
```

For each row, the command:

1. downloads authorized audio to `data/raw_audio/<NNN>.mp3`;
2. normalizes it to a 16 kHz mono WAV;
3. aligns every canonical ayah;
4. validates complete, contiguous coverage of the recording; and
5. regenerates the combined Anki package.

The resulting deck is written to:

```text
data/output/anki/quran_quarter_hizb.apkg
```

Existing raw recordings are reused by default:

```bash
# Replace existing downloads explicitly
scripts/run_quran_pipeline.sh my-surahs.csv --force-download --device cuda

# Download and align without exporting Anki
scripts/run_quran_pipeline.sh my-surahs.csv --no-deck --device cpu
```

Only download recordings you are authorized to use.

### Run from existing audio

Place recordings under `data/raw_audio/` using zero-padded Surah numbers, such
as `005.mp3`, then run:

```bash
python scripts/run_pipeline.py --surahs 5 --device cuda
python scripts/generate_anki_cards.py
```

The optional repetition-aware word strategy is explicit and does not determine
flashcard playback boundaries:

```bash
python scripts/run_pipeline.py --surahs 5 --strategy word --device cuda
```

See [Quran Anki export details](scripts/anki_export/README.md) for alignment
artifacts, card fields, media packaging, and validation rules.

## Subtitles and media

Subtitle and media workflows generate sentence-level cards in batches. Source
identity, translation, speech, and extracted media are cached; rerunning a batch
updates existing notes instead of duplicating them.

### Subtitle files

```bash
flashcards subtitles lesson.srt \
  --deck "Japanese::Lesson 1" \
  --language ja \
  --translate-to en
```

ASS style selection is supported:

```bash
flashcards subtitles lesson.ass \
  --deck "Japanese::Lesson 1" \
  --language ja \
  --style JP-ja
```

### Video and audio

Use an existing subtitle track:

```bash
flashcards media movie.mkv \
  --subtitles movie.vi.srt \
  --language vi \
  --out movie.json
```

Or prepare a local ASR model and transcribe media without subtitles:

```bash
python -m pip install -e ".[asr]"
flashcards-prepare-asr --model medium
flashcards media podcast.mp3 \
  --language vi \
  --asr-model medium \
  --out podcast.json
```

Media extraction produces a reusable timed transcript artifact rather than
coupling transcription directly to a single card template.

See [Batch media and subtitle flashcards](docs/MEDIA_FLASHCARDS.md) for
supported formats, caches, translation, and Anki configuration.

## Productive language islands

A language island is a small set of connected sentences about a topic the
learner expects to discuss. Each UTF-8 text file becomes an ordered Anki
subdeck. Cards prompt with the source-language sentence and reveal the complete
target-language translation with audio.

Example layout:

```text
islands/vietnamese/01_introduction.txt
islands/vietnamese/02_daily_routine.txt
islands/vietnamese/03_family_and_friends.txt
```

Generate the deck hierarchy:

```bash
flashcards islands islands/vietnamese \
  --language vi \
  --deck "Vietnamese::Islands"
```

Files are sorted by name. Translation, speech, and note identities are cached,
so an island can be revised and regenerated safely.

## Books and plain text

The text workflow creates one ordered card per sentence without filtering out
headings or fragments. Each note records its source position, and translation
and speech are cached between runs.

```bash
flashcards text book.txt \
  --language fr \
  --translate-to en \
  --audio google \
  --deck "French::Book"
```

Ancient Greek and Latin can use MMS speech:

```bash
uv run --extra classical flashcards text plato.txt \
  --language grc \
  --translate-to en \
  --audio mms \
  --deck "Greek::Plato"
```

Microsoft voices are also available:

```bash
uv run --extra microsoft flashcards text book.txt \
  --language de \
  --translate-to en \
  --audio microsoft \
  --deck "German::Book"
```

## Classical Greek and Latin

The classical reading workflow retrieves source-language editions through
Canonical Text Services and preserves the scholarly identity of every passage.
Each note records:

- author and work;
- edition description;
- traditional passage citation;
- edition-specific passage CTS URN;
- a Scaife Viewer source link;
- translation; and
- Ancient Greek or Latin MMS audio.

Friendly names are used for discovery, while edition and passage identity
remain explicit. For example:

```text
urn:cts:greekLit:tlg0012.tlg001.perseus-grc1:1.1
```

The Perseus CTS inventory is cached under `data/cts/`.

### Browse the catalog

```bash
uv run --extra classical flashcards classical authors
uv run --extra classical flashcards classical works --author homer
```

### Generate a reading deck

Resolve a source-language edition from friendly names:

```bash
uv run --extra classical flashcards classical text \
  --author homer \
  --work iliad \
  --passage 1.1-1.20 \
  --deck "Greek::Homer::Iliad"
```

Or select an edition directly:

```bash
uv run --extra classical flashcards classical text \
  --urn urn:cts:greekLit:tlg0012.tlg001.perseus-grc1 \
  --passage 1.1-1.20 \
  --deck "Greek::Homer::Iliad"
```

Passage ranges are expanded through the edition's valid-reference inventory and
retrieved one canonical citation at a time.

### Migration maintenance

The completed corpus-based vocabulary migration remains available for repair
and maintenance:

```bash
uv run --extra classical flashcards classical migrate
uv run --extra classical flashcards classical repair-audio
```

See [Classical corpus migration](scripts/classical_cloze/README.md) for corpus
setup, unmatched-note handling, and recovery procedures.

## Data and repeatability

The workflows share several operational properties:

- deterministic note identifiers;
- explicit caches for network and model work;
- source provenance stored on generated notes;
- immutable timed media artifacts where practical; and
- Anki as the editor, scheduler, and long-term review store.

Quran pronunciation, tajwid, and memorization should still be checked with a
qualified teacher. Machine-generated translations and classical audio should be
reviewed against the cited source editions.

## Documentation

- [Documentation index](docs/README.md)
- [Media and subtitle cards](docs/MEDIA_FLASHCARDS.md)
- [Quran Anki implementation](scripts/anki_export/README.md)
- [Classical migration maintenance](scripts/classical_cloze/README.md)
- [Python API and artifact boundaries](src/flashcards/README.md)
- [Legacy Hifth web application](hifth/README.md)

## Development

Run the complete test suite:

```bash
uv run --with pytest --extra quran --extra anki --extra classical pytest -q
```

The original Hifth web application remains under `hifth/` as an independent
legacy SBT build. It is not required by the current flashcard workflows.
