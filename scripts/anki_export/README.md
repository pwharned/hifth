# Anki export: page-based Quarter-Hizb recitation cards

Generates one interactive listen/recite card per Quarter-Hizb (QH). Cards use
the canonical 15-line Madinah Mushaf, play one new ayah per round, and provide
a cumulative memory-recall period within each Mushaf page block.

Only Surahs with verified direct ayah alignment
(`data/output/ayah_verified/*_ayahs.json`) are included. Canonical text comes
from `data/text/`; legacy word alignment is not required by the cards.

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
not reflow its lines. Quran text is hidden while listening and the cumulative
page passage is revealed during the learner's recitation period. `--no-mushaf`
disables this renderer for offline structural testing.

The card includes an ayah scrubber with previous/next controls. Scrubbing does
not play audio accidentally; **Play this ayah** plays only the selected ayah,
while **Play page through this ayah** plays continuously from the first target
ayah on that Mushaf page through the selection. Both leave the cumulative
passage visible for untimed practice afterward. The native audio control plays
the complete QH without interruption. The APKG contains one ordinary QH audio
clip, and card JavaScript seeks to the needed ayah boundaries. It does not bake
repetition or silence into specialized audio files.

Matching repeat controls loop either the selected ayah or the cumulative page
passage seven times. The active repeat control becomes a stop control; pressing
it again cancels the loop immediately. After the final pass, the card enters the
same visible, untimed recitation state as ordinary playback.

During uninterrupted full-QH playback, the ayah scrubber follows the current
audio position. Pressing **Play this ayah** temporarily replays that tracked
ayah. When it finishes, the player seeks to the following ayah and remains
paused; the learner resumes manually with the native audio Play control. Moving
the scrubber instead exits that full-playback context and returns to Ready.

Verified ayah artifacts already cover the entire Surah contiguously: every end
is the following ayah's start, the first segment begins at zero, and the final
segment ends at the recording duration. The exporter preserves those boundaries.

During **Listen**, Quran glyphs are hidden without collapsing the page layout.
During **Recite**, the current ayah and previously covered target ayahs on its
page are revealed in their fixed Mushaf positions.

Pausing any active playback with the native audio control temporarily reveals
the cumulative passage through the tracked ayah. Resuming hides it again.
Internal pauses used for boundaries and repeat loops do not trigger this reveal.

Madinah Mushaf fonts and Quran text © King Fahd Glorious Quran Printing Complex
(مجمع الملك فهد لطباعة المصحف الشريف). QCF4 packaging and page metadata are from
[`quran-qcf4`](https://github.com/MohamadHajjRabee/quran-qcf4); calligraphy is by
Uthman Taha. These assets must remain unmodified and are used for Quranic rendering.

## Notes / caveats

- The player and scrubber use inline JavaScript supported by Anki Desktop,
  AnkiDroid, and AnkiMobile.
- Audio is trimmed per QH from `data/processed_audio/<surah>.wav` using
  verified ayah boundaries and concatenated across Surah
  boundaries. Missing processed audio or an ffmpeg failure skips the card
  unless `--no-audio` is used.
- Cross-Surah QHs are supported when all required verified JSON and processed
  WAV files exist.
- `quran_data.py` remains independently maintained from the Scala `QuranData`.
