# Batch media and subtitle flashcards

The `flashcards` command batch-generates cards and sends them to AnkiConnect.
Anki is the review and editing interface: generate the complete batch, then
delete or edit cards in Anki as needed.

## Installation

```bash
python -m pip install -e ".[asr]"
```

Anki Desktop, AnkiConnect, and ffmpeg must be installed. Translation and TTS
use Google consumer endpoints and therefore require internet access.

## Subtitle batches

```bash
flashcards subtitles lesson.srt \
  --deck "Japanese::Lesson 1" \
  --language ja --translate-to en

flashcards subtitles lesson.ass \
  --deck "Japanese::Lesson 1" \
  --language ja --style JP-ja
```

Each cue is translated, given sentence TTS, and published with a deterministic
cue identity. A cache prevents repeated translation and synthesis. Re-running
updates existing cards rather than duplicating them.

## Media extraction and ASR

```bash
flashcards-prepare-asr --model medium
flashcards media movie.mkv --language vi --asr-model medium --out movie.json
flashcards media movie.mp4 --subtitles movie.vi.srt --language vi --out movie.json
```

Media extraction creates an immutable timed transcript artifact. The artifact
is a reusable source boundary for batch recipes; no separate web app is needed.

## Specialist workflows

```bash
uv run --extra classical flashcards classical migrate
uv run --extra classical flashcards classical repair-audio
uv run --extra classical flashcards classical repair-audio --tempo 0.9

flashcards quran align --surahs 1 2 3 --device cuda
flashcards quran export --qh-start 1 --qh-end 20
```

Audio repair is independent and idempotent. It derives each clip from the
current displayed card text, so it can be rerun after manual edits or fixes.

## Plain-text books

Create one ordered, non-cloze card for every sentence in a UTF-8 text file:

```bash
# Any language supported by Google translation and speech
uv run flashcards text book.txt --language fr --translate-to en \
  --audio google --deck "French::Book"

# Ancient Greek or Latin with MMS speech
uv run --extra classical flashcards text plato.txt --language grc \
  --translate-to en --audio mms --deck "Greek::Plato"

# Microsoft speech (downloads the optional provider automatically)
uv run --extra microsoft flashcards text book.txt --language de \
  --translate-to en --audio microsoft --deck "German::Book"
```

Paragraphs are split on Unicode sentence punctuation. Nothing is filtered:
unpunctuated headings and fragments remain cards. Cards contain a zero-padded
position field and are inserted in source order. Translation and audio are
cached, and stable sentence IDs make reruns safe.

## Productive language islands

Put each English island in a separate `.txt` file. A file may contain one
connected paragraph or one sentence per line. Generate one target-language
subdeck per file:

```bash
uv run flashcards islands islands/vietnamese \
  --language vi --deck "Vietnamese::Islands"
```

Files are sorted by filename and become numbered subdecks. For example,
`01_work.txt` and `02_travel.txt` become `001 work` and `002 travel`. Each card
asks with the English sentence on the front. The back reveals the complete
target-language translation and plays its audio. These are ordinary Basic
cards, not cloze cards. Translation, speech, and stable note identities are
cached just like the other batch workflows.

To keep due reviews grouped by island, study the parent deck and set its
**Review sort order** to **Deck, then due date**. For initial source order, use
**New card gather order: Deck** and **New card sort order: Order gathered**.
