# Hifth flashcard workflows

This repository contains several focused tools for turning audio, text, and
corpora into repeatable Anki study material. Choose the workflow that matches
what you want to learn.

| Goal | Command or guide |
|---|---|
| Memorize Quran with a chosen reciter and the Madinah Mushaf | [`scripts/run_quran_pipeline.sh`](#quran-memorization) |
| Make cards from subtitles, films, or recordings | [`flashcards subtitles` / `flashcards media`](#subtitles-and-media) |
| Build productive speaking “islands” | [`flashcards islands`](#productive-language-islands) |
| Turn a book or text into ordered sentence cards | [`flashcards text`](#books-and-plain-text) |
| Build citable reading decks from Greek and Latin editions | [`flashcards classical text`](#classical-greek-and-latin) |

## Common requirements

- Python 3.11 or newer
- `ffmpeg` on `PATH` for audio processing
- Anki Desktop and
  [AnkiConnect](https://ankiweb.net/shared/info/2055492159) for workflows that
  publish directly to Anki

Install the repository in editable mode, adding only the extras needed by the
workflow you use:

```bash
python -m pip install -e .

# Examples of optional capabilities
python -m pip install -e ".[quran,anki]"
python -m pip install -e ".[asr]"
python -m pip install -e ".[classical]"
python -m pip install -e ".[microsoft]"
```

`uv run --extra <name>` can be used instead of installing an extra permanently.

---

## Quran memorization

### Why this is different

Most Quran applications couple their study method to a fixed set of recordings.
This workflow lets the learner supply the reciter they actually follow and then
builds page-aware Anki practice around that recording.

Its main value is the combination of:

- **Direct canonical alignment.** The Quran text is already known, so the
  canonical flashcard pipeline force-aligns ordered ayah text directly instead
  of asking speech recognition to guess what was recited. A separate
  repetition-aware word strategy is retained for other use cases.
- **Exact visual context.** Cards use the 15-line King Fahd Madinah Mushaf with
  fixed line and word positions. The page never reflows, preserving spatial
  memory used during memorization.
- **Page-based cumulative practice.** A card introduces one ayah, then supports
  recitation from the first target ayah on that page through the selected ayah.
  Text is hidden while listening and revealed while the learner recites.
- **Flexible playback.** The learner can play one ayah, play the current page
  block through the selected ayah, scrub to another ayah, or play the complete
  Quarter-Hizb.
- **Safe Anki migration.** Stable note GUIDs update existing Quarter-Hizb cards
  without discarding their review schedules.

![Quarter-Hizb recitation card showing the Madinah Mushaf page, audio controls, and ayah scrubber](docs/images/quarter-hizb-recitation-card.png)

### Fastest path: YouTube CSV to Anki

Install `yt-dlp`, plus the Quran and Anki extras:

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

An editable example is available at
[`docs/quran-youtube-example.csv`](docs/quran-youtube-example.csv).

Run the complete workflow:

```bash
scripts/run_quran_pipeline.sh my-surahs.csv --device cuda
```

This command validates the CSV before starting, then for each row:

1. downloads authorized audio to `data/raw_audio/<NNN>.mp3`;
2. normalizes it to a 16 kHz mono WAV;
3. directly aligns every canonical ayah;
4. verifies complete, contiguous, zero-to-end audio coverage; and
5. generates the combined Anki package.

Import the result into Anki:

```text
data/output/anki/quran_quarter_hizb.apkg
```

Existing raw MP3s are reused. Replace them explicitly with `--force-download`,
or run download and alignment without deck export using `--no-deck`:

```bash
scripts/run_quran_pipeline.sh my-surahs.csv --force-download --device cuda
scripts/run_quran_pipeline.sh my-surahs.csv --no-deck --device cpu
```

Only download recordings you are authorized to use.

### Manual Quran commands

If audio is already named `data/raw_audio/005.mp3`:

```bash
# Canonical ayah alignment (the default)
python scripts/run_pipeline.py --surahs 5 --device cuda

# Build all Quarter-Hizb cards supported by verified data
python scripts/generate_anki_cards.py
```

The optional repetition-aware word workflow is explicit and is not used for
flashcard playback boundaries:

```bash
python scripts/run_pipeline.py --surahs 5 --strategy word --device cuda
```

See [Quran export details](scripts/anki_export/README.md) for artifact paths,
validation rules, and card behavior.

---

## Subtitles and media

### Why this is useful

This is a batch-first alternative to creating language cards one clip at a
time. Cards have deterministic identities, and translation, speech, and media
work are cached. Re-running the same source updates cards instead of creating
duplicates.

The media importer also produces an immutable timed transcript artifact. That
artifact separates expensive transcription/extraction from later card recipes,
making experiments repeatable.

### Subtitle files

Publish every complete subtitle cue with translation and sentence audio:

```bash
flashcards subtitles lesson.srt \
  --deck "Japanese::Lesson 1" \
  --language ja --translate-to en
```

ASS style selection is supported:

```bash
flashcards subtitles lesson.ass \
  --deck "Japanese::Lesson 1" \
  --language ja --style JP-ja
```

### Film, video, or audio

Use supplied subtitles when available:

```bash
flashcards media movie.mkv \
  --subtitles movie.vi.srt --language vi --out movie.json
```

Or install local ASR and transcribe media without subtitles:

```bash
python -m pip install -e ".[asr]"
flashcards-prepare-asr --model medium
flashcards media podcast.mp3 --language vi --asr-model medium --out podcast.json
```

See the [media flashcard guide](docs/MEDIA_FLASHCARDS.md) for formats, caching,
and Anki requirements.

---

## Productive language islands

### Why this is useful

Language islands are small groups of connected sentences about topics the
learner expects to discuss: work, family, food, travel, or a daily routine.
Unlike recognition cards, each card prompts with the learner's source language
and asks for productive recall in the target language.

Each text file becomes its own ordered Anki subdeck. Translation, target-language
audio, and stable note identities are cached, so islands can be edited and
regenerated safely.

### Use it

Place one island in each UTF-8 `.txt` file:

```text
islands/vietnamese/01_introduction.txt
islands/vietnamese/02_daily_routine.txt
islands/vietnamese/03_family_and_friends.txt
```

Generate the subdecks:

```bash
flashcards islands islands/vietnamese \
  --language vi \
  --deck "Vietnamese::Islands"
```

The front shows the English sentence. The back reveals the complete translated
sentence and plays its audio.

---

## Books and plain text

### Why this is useful

This workflow preserves the source order of a book rather than selecting only
sentences that happen to fit a vocabulary filter. Headings and fragments remain
cards, positions are stable, and generation can resume from cached translation
and speech.

### Use it

```bash
flashcards text book.txt \
  --language fr --translate-to en \
  --audio google \
  --deck "French::Book"
```

Ancient Greek and Latin can use MMS speech:

```bash
uv run --extra classical flashcards text plato.txt \
  --language grc --translate-to en \
  --audio mms \
  --deck "Greek::Plato"
```

Microsoft speech is also available:

```bash
uv run --extra microsoft flashcards text book.txt \
  --language de --translate-to en \
  --audio microsoft \
  --deck "German::Book"
```

---

## Classical Greek and Latin

### Why this is different

This workflow turns a scholarly digital edition into an ordered reading deck
without losing its identity. Each note retains its author, work, edition,
traditional passage reference, full CTS URN, and a link back to Scaife Viewer.
Ancient Greek or Latin audio is generated with MMS TTS.

Friendly author and work names are only a discovery layer. Internally, the
project uses edition-specific Canonical Text Services identifiers such as:

```text
urn:cts:greekLit:tlg0012.tlg001.perseus-grc1:1.1
```

The Perseus CTS inventory is cached locally, making author/work discovery
repeatable while preserving the exact source edition on every card.

### Use it

Install the classical dependencies and list available authors:

```bash
uv run --extra classical flashcards classical authors
```

List works and available source-language editions:

```bash
uv run --extra classical flashcards classical works --author homer
```

Generate an ordered deck using friendly names:

```bash
uv run --extra classical flashcards classical text \
  --author homer --work iliad \
  --passage 1.1-1.20 \
  --deck "Greek::Homer::Iliad"
```

Or select an exact edition directly:

```bash
uv run --extra classical flashcards classical text \
  --urn urn:cts:greekLit:tlg0012.tlg001.perseus-grc1 \
  --passage 1.1-1.20 \
  --deck "Greek::Homer::Iliad"
```

The completed vocabulary-card migration remains available as a maintenance
workflow:

```bash
uv run --extra classical flashcards classical migrate
uv run --extra classical flashcards classical repair-audio
```

---

## Safety and repeatability

Across the workflows, the project favors:

- stable note identities so regeneration updates rather than duplicates;
- explicit caches for expensive network or model work;
- immutable media/transcript artifacts where practical;
- local processing for Quran alignment and optional media ASR; and
- Anki as the editor, scheduler, and long-term review store.

Generated material remains a study aid. Quran pronunciation, tajwid, and
memorization should still be checked with a qualified teacher.

## More documentation

- [Documentation index](docs/README.md)
- [Media and subtitle cards](docs/MEDIA_FLASHCARDS.md)
- [Quran Anki implementation](scripts/anki_export/README.md)
- [Classical migration maintenance](scripts/classical_cloze/README.md)
- [Python API and artifact boundaries](src/flashcards/README.md)
- [Legacy Hifth web application](hifth/README.md)

## Development

Run the complete test suite:

```bash
uv run --with pytest --extra quran --extra anki pytest -q
```

The original Hifth web application is retained under `hifth/` as an independent
legacy SBT build. It is not required for the current flashcard workflows.
