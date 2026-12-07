# Anki export: page-based Quarter-Hizb recitation cards

Generates one interactive listen/recite card per Quarter-Hizb (QH). Cards use
the canonical 15-line Madinah Mushaf, play one new ayah per round, and provide
a cumulative memory-recall period within each Mushaf page block.

Only Surahs with a verified aligned JSON (`data/output/verified/*.json`) are
included; QH spans needing unverified Surahs are skipped and reported.

## Run

```bash
python scripts/generate_anki_cards.py                       # attempt all QH IDs 1-240
python scripts/generate_anki_cards.py --qh-start 1 --qh-end 20
python scripts/generate_anki_cards.py --no-audio   # structural export without audio
```

Output: `data/output/anki/quran_quarter_hizb.apkg` (import directly into Anki).
Re-importing a regenerated package with updates enabled replaces existing QH
notes by stable GUID while preserving their review scheduling. After updating
audio, **Tools > Check Media** can remove old clips that Anki no longer uses.

The canonical exporter reuses the original Quarter-Hizb model, deck, and stable
note GUIDs. Importing its package updates existing cards while preserving their
review scheduling:

```bash
python scripts/generate_anki_cards.py --qh-start 1 --qh-end 20
```

It creates `data/output/anki/quran_quarter_hizb.apkg` in the existing
`Quran::Quarter-Hizb Memorization` deck. Each canonical Mushaf page is
a recall block. A round plays only its new ayah, then pauses long enough to
recite from the first target ayah on that page through the new ayah. The
front indicates whether to listen or recite, reveals the cumulative passage as
recitation guidance, and displays a countdown to the next phase. Because cumulative
practice grows quadratically, start with a small `--qh-start/--qh-end` range.

By default the card renders the complete canonical 15-line Mushaf pages containing
the QH. Page metadata and QCF4 fonts are cached under `data/qcf4/`, and the needed
fonts are embedded in the APKG for offline use. The page scales as a unit and does
not reflow its lines. Completed cumulative ayahs are emphasized, future ayahs are
dimmed, and surrounding page context remains visible. `--no-mushaf` disables this
renderer for offline structural testing.

The card includes an ayah scrubber with previous/next controls. Scrubbing does
not play audio accidentally; **Play this ayah** starts the selected round. The
APKG contains one ordinary QH audio clip, and card JavaScript seeks to each
ayah boundary, pauses it, runs the cumulative page-recall timer, and advances.
It does not bake repetition or silence into specialized audio files.

Word aligners can leave gaps or overlaps at ayah boundaries. Export therefore
derives contiguous playback spans without rewriting the verified word data. A
positive gap is assigned to the preceding ayah so its trailing recitation is
not cut off; an overlap is split at its midpoint. Consequently, one ayah's
playback end is exactly the following ayah's playback start.

During **Listen**, the current ayah and previously covered target ayahs on its
page are revealed in their fixed Mushaf positions. During **Recite**, every
Quran glyph is hidden without collapsing the page layout. The learner can scrub
back and replay any ayah to reveal and check that cumulative point again.

Madinah Mushaf fonts and Quran text © King Fahd Glorious Quran Printing Complex
(مجمع الملك فهد لطباعة المصحف الشريف). QCF4 packaging and page metadata are from
[`quran-qcf4`](https://github.com/MohamadHajjRabee/quran-qcf4); calligraphy is by
Uthman Taha. These assets must remain unmodified and are used for Quranic rendering.

## Notes / caveats

- The player and scrubber use inline JavaScript supported by Anki Desktop,
  AnkiDroid, and AnkiMobile.
- Audio is trimmed per QH from `data/processed_audio/<surah>.wav` using
  first/last word timestamps (+250ms pad) and concatenated across Surah
  boundaries. Missing processed audio or an ffmpeg failure skips the card
  unless `--no-audio` is used.
- Cross-Surah QHs are supported when all required verified JSON and processed
  WAV files exist.
- `quran_data.py` remains independently maintained from the Scala `QuranData`.
