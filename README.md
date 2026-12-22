# Hifth language-learning tools

This repository contains several independent audio and flashcard workflows:

1. **General media flashcards** turn subtitled or transcribed audio/video in
   any supported language into reviewed Anki cloze cards.
2. **Quran alignment and Anki export** align a chosen reciter with Uthmani text
   and produce Quarter-Hizb memorization cards.
3. **Classical Greek and Latin migration** replaces vocabulary notes with
   attested corpus examples, audio, translations, and citations.
4. **Legacy Hifth application** is the original Quran study web application.

See the [documentation index](docs/README.md) to choose a workflow. The most
common entry points are the [media flashcard guide](docs/MEDIA_FLASHCARDS.md),
the Quran workflow below, and the
[classical cloze guide](scripts/classical_cloze/README.md).

## Quran memorization with your preferred reciter

Many Quran-learning applications offer only a fixed collection of recordings.
Those recordings may become outdated, vary in quality, or omit the particular
reciter a learner follows. This project takes a different approach: you provide
the recitation. If you have an audio recording from YouTube or another source
you are authorized to use, the project can align it with the Uthmani Quran text
and turn it into audio-backed Anki flashcards.

Memorization is closely connected to repeated listening. Using a familiar
reciter can reinforce pronunciation, rhythm, pauses, and transitions between
ayahs. It also lets you use the same recitation for listening practice and
scheduled recall.

The generated deck divides the Quran into its 240 traditional Quarter-Hizb
sections. Each card includes:

- Exact 15-line Madinah Mushaf pages with canonical word positioning
- Ayah-level audio clipped directly from your chosen recording
- Page-based cumulative recall periods with a visible countdown
- An ayah scrubber with single-ayah and cumulative page playback
- Anki scheduling that brings difficult passages back more often

![Quarter-Hizb recitation card showing the Madinah Mushaf page, timer, audio player, and ayah scrubber](docs/images/quarter-hizb-recitation-card.png)

The canonical card format treats each Mushaf page as a memorization block. A
typical review proceeds as follows:

1. Play the next new ayah while the Quran text remains hidden.
2. When playback stops, the cumulative passage is revealed in its fixed Mushaf
   position and the recitation timer begins.
3. Recite from the first target ayah on that page through the newly learned
   ayah while following the displayed Mushaf text.
4. If necessary, scrub back and replay an ayah to check the passage.
5. Continue until the page block and Quarter-Hizb are complete.
6. Let Anki schedule the next review.

The page-based blocks preserve the spatial memory of the printed Mushaf while
the increasing recall period practises transitions between ayahs. You can begin
with only the Surahs you are studying and add more later without losing existing
Anki review history.

At a high level, the project takes your Surah audio, obtains the corresponding
Uthmani text, matches each word to its position in the recording, and packages
the aligned text and audio as Anki cards. See
[Generating alignment data](#generating-alignment-data-for-the-entire-quran)
when you are ready to create a deck.

These cards are study aids, not replacements for a qualified teacher. A teacher
remains important for correcting pronunciation, tajwid, and memorization errors
that automated tools cannot reliably detect.

## General-purpose media flashcards

The repository contains a batch-first language-learning card engine. It can
parse subtitle files, extract embedded subtitles, use local speech recognition,
translate complete cues, generate audio, and publish cards through AnkiConnect.
Anki remains the card editor and review store.

Media can use external subtitles, an embedded source-language text track, or
local speech recognition when neither is available:

```bash
python -m pip install -e ".[asr]"

# Explicit one-time ASR model download. Imports never download model weights.
flashcards-prepare-asr --model medium

# Translate, synthesize and publish a complete subtitle batch
flashcards subtitles movie.vi.srt --deck "Vietnamese::Movies" \
  --language vi --translate-to en

# Extract embedded Vietnamese subtitles when available, otherwise local ASR
flashcards media movie.mkv \
  --language vi --asr-model medium --out projects/movie.json

# Audio-only input follows the same ASR fallback
flashcards media podcast.mp3 \
  --language vi --asr-model medium --out projects/podcast.json
```

Batch generation is deterministic and cache-backed, so interrupted runs can be
resumed and existing cards updated. Generate broadly, then delete or edit cards
in Anki. See the [media flashcard guide](docs/MEDIA_FLASHCARDS.md) and
[`src/flashcards/README.md`](src/flashcards/README.md).

## Project structure

```
src/flashcards/       - Python media/subtitle/ASR artifact generator
src/quran_alignment/ - Python alignment pipeline (normalize → align → validate)
scripts/             - pipeline runner + Anki deck generator
  classical_cloze/   - Greek and Latin corpus migration and translation tools
tests/               - Python artifact/alignment tests
docs/                - workflow-oriented user documentation
data/
  raw_audio/         - source MP3s per Surah (001.mp3 ... 114.mp3)
  text/              - cached Uthmani text per Surah
  processed_audio/   - normalized 16kHz mono WAVs (pipeline output)
  output/
    ayah_aligned/    - direct canonical ayah alignment output (pre-QA)
    ayah_verified/   - QA-passed ayah boundaries used by Anki cards
    aligned/         - optional repetition-aware word alignment output
    verified/        - QA-passed word data used by the legacy web player
    anki/            - generated .apkg deck output

hifth/                    - legacy Quran memorization app with its own SBT build
  shared/                 - Quran domain and typed WebSocket messages
  backend/                - legacy SRS backend and static asset server
  frontend/               - legacy Laminar memorization player
  static/                 - generated legacy Scala.js output
```

## Generating alignment data for the entire Quran

The canonical alignment pipeline directly force-aligns small ordered blocks of
known ayah text with a Quran-recitation CTC acoustic model. It does not
transcribe the recitation first. Adjacent blocks overlap by one ayah for context,
and the resulting starts define one contiguous interval per ayah for playback.

The separate repetition-aware word strategy remains available for applications
that need word highlighting. It deliberately transcribes first because a reciter
may repeat words within an ayah.

### 1. Environment

```bash
conda env create -f environment.yml
conda activate quran
python -m pip install -e .
```

Requires `ffmpeg` on PATH for normalization and Anki audio export. A CUDA GPU is
recommended for CTC acoustic-model inference; `--device cpu` also works.

### 2. Inputs

Place the recitation audio before running the pipeline:

- `data/raw_audio/<NNN>.mp3` — one recitation file per Surah (`001.mp3` … `114.mp3`)

For example, download audio from YouTube with `yt-dlp` and name it for Surah 3:

```bash
yt-dlp \
  --remote-components ejs:github \
  --extractor-args "youtube:player_client=default,-android_vr,-android_sdkless" \
  -x --audio-format mp3 \
  -o "data/raw_audio/003.%(ext)s" \
  "https://www.youtube.com/watch?v=0UITOdeCk9w"
```

Change `003` and the URL for another Surah. The output basename must be the
zero-padded Surah number so the pipeline can locate it. Only download audio
that you are authorized to use.

#### End-to-end YouTube CSV batch

To download and process multiple Surahs in one command, create a CSV with one
YouTube URL per Surah:

```csv
surah,youtube_url
1,https://www.youtube.com/watch?v=VIDEO_ID_FOR_SURAH_1
2,https://www.youtube.com/watch?v=VIDEO_ID_FOR_SURAH_2
```

An editable example is available at
[`docs/quran-youtube-example.csv`](docs/quran-youtube-example.csv). Run:

```bash
scripts/run_youtube_csv.sh my-surahs.csv --device cuda
```

The batch validates the complete CSV before doing any work, extracts each audio
file to `data/raw_audio/<NNN>.mp3`, normalizes it, runs canonical ayah alignment
and validation, and exports one combined `data/output/anki/quran_quarter_hizb.apkg`.
Existing raw MP3s are reused by default; use `--force-download` to replace them.
Use `--no-deck` to download and align without building the Anki package. The
command requires `yt-dlp` and `ffmpeg` on `PATH` and only authorized recordings
should be downloaded.

The aligner downloads canonical Uthmani text from Quran.com when it is missing
and caches it at `data/text/<NNN>_uthmani.json`; it does not need to be
predownloaded. Existing cache files are reused.

### 3. Run the pipeline

Each Surah goes through three canonical steps: normalization to a 16 kHz mono
WAV, direct alignment of canonical ayah text, and validation. Validation requires
every ayah, optional Bismillah handling, contiguous boundaries, a first start of
zero, and a final end equal to the complete recording duration.

For the **entire Quran** (all 114 Surahs):

```bash
python scripts/run_pipeline.py --all --device cuda
```

For a subset (e.g. resuming after a failure, or just a few Surahs):

```bash
python scripts/run_pipeline.py --surahs 1 2 3 --device cpu
```

The repetition-aware word strategy is explicit and is not used by the cards:

```bash
python scripts/run_pipeline.py --surahs 1 2 3 --strategy word --device cuda
```

The runner prints a pass/fail summary and exits non-zero if any Surah fails.
Re-run a specific canonical alignment after fixing a hard failure:

```bash
python -m src.quran_alignment.ayah_align --surah N --device cuda
python -m src.quran_alignment.ayah_validate --surah N
```

Cards require canonical text plus a promoted artifact in
`data/output/ayah_verified/`. Partial Quran coverage is fine; unavailable
Quarter-Hizb spans are skipped. The legacy web player continues to consume the
separate word artifacts in `data/output/verified/`.

## Generating a full Anki deck

Once some (or all) Surahs are verified, generate the interactive
Quarter-Hizb flashcard deck:

```bash
python scripts/generate_anki_cards.py
```

This produces `data/output/anki/quran_quarter_hizb.apkg`, ready to import
into Anki. With no range flags, the generator attempts all QH IDs 1 through
240 and skips those whose required data is unavailable. Useful flags:

```bash
python scripts/generate_anki_cards.py --qh-start 1 --qh-end 20   # subset, e.g. while verifying incrementally
python scripts/generate_anki_cards.py --no-audio                  # skip ffmpeg trimming (faster, smaller deck)
python scripts/generate_anki_cards.py --out my_deck.apkg --deck-name "Quran::My Deck"
```

Each card uses the canonical 15-line Madinah Mushaf layout and treats each page
as a recall block. A round plays only its new ayah, reveals that ayah and the
previously covered ayahs on its page, then hides the text for a cumulative
recitation period. An ayah scrubber supports interruption and replay. A QH
crossing a Surah boundary is supported: its ordinary per-Surah audio clips are
trimmed and concatenated, while JavaScript seeks to each ayah boundary. Every
Surah used by the QH must have `data/output/verified/<NNN>_aligned.json`; audio
generation also requires `data/processed_audio/<NNN>.wav`.
See `scripts/anki_export/README.md` for implementation details and caveats.

Re-running the generator after verifying more Surahs is safe and
idempotent — note GUIDs are stable per QH id, so re-importing the
updated deck into Anki updates existing cards rather than duplicating
them and preserves their scheduling. Enable updating existing notes in the
Anki import options. Changed audio may leave the previous clips unused;
Anki's **Tools > Check Media** can remove them after import.

## Legacy Hifth application

The original Quran memorization web application remains available as an
independent SBT build. See [`hifth/README.md`](hifth/README.md). It is not
required for Quran or general flashcard generation.
