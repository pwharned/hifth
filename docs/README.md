# Documentation

Choose the workflow that matches the material you want to study.

| Goal | Start here |
|---|---|
| Make language-learning cards from audio or video | [Media flashcards](MEDIA_FLASHCARDS.md) |
| Align Quran recitation and generate Anki cards | [Root Quran guide](../README.md#quran-memorization) |
| Build Greek and Latin reading decks from CTS editions | [Root classical guide](../README.md#classical-greek-and-latin) |
| Maintain the completed vocabulary migration | [Classical corpus migration](../scripts/classical_cloze/README.md) |
| Develop or run the legacy Hifth web app | [Legacy Hifth](../hifth/README.md) |
| Restore the Greek/Latin migration after remote sync | [Anki sync recovery](ANKI_SYNC_RECOVERY.md) |

## Technical References

- [Media artifact contract](../src/flashcards/README.md)
- [Media artifact contract](../src/flashcards/schema/media-artifact-v1.schema.json)
- [Quran Anki export details](../scripts/anki_export/README.md)
- [Classical corpus coverage](../scripts/classical_cloze/EXPANDED_REPORT.md)
- [Classical unmatched-card analysis](../scripts/classical_cloze/UNMATCHED_ANALYSIS.md)

The Python package provides the batch flashcard API and command line application.
The legacy Hifth application under `hifth/` has an independent SBT build.
