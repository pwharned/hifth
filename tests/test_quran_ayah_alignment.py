from __future__ import annotations

import unittest

from src.quran_alignment.ayah_align import alignment_tokens, group_canonical_ayahs
from src.quran_alignment.ayah_validate import validate_ayah_artifact


class QuranAyahAlignmentTests(unittest.TestCase):
    def test_groups_known_words_into_ordered_ayah_text(self) -> None:
        words = [
            {"surah": 5, "ayah": 1, "text": "يَا"},
            {"surah": 5, "ayah": 1, "text": "أَيُّهَا"},
            {"surah": 5, "ayah": 2, "text": "وَلَا"},
        ]
        self.assertEqual(
            group_canonical_ayahs(words),
            [
                {"surah": 5, "ayah": 1, "text": "يَا أَيُّهَا"},
                {"surah": 5, "ayah": 2, "text": "وَلَا"},
            ],
        )

    def test_tokenization_uses_known_text_without_transcription(self) -> None:
        dictionary = {"ي": 1, "ا": 2, "|": 3, "ه": 4}
        self.assertEqual(alignment_tokens("يَا هُ", dictionary).tolist(), [1, 2, 3, 4])

    def test_validator_requires_contiguous_monotonic_ayahs(self) -> None:
        valid = {
            "audio_duration_ms": 3_000,
            "expected_ayah_count": 2,
            "includes_bismillah": False,
            "ayahs": [
                {"ayah": 1, "start_ms": 0, "end_ms": 1_000},
                {"ayah": 2, "start_ms": 1_000, "end_ms": 3_000},
            ],
        }
        self.assertEqual(validate_ayah_artifact(valid), [])
        valid["ayahs"][1]["start_ms"] = 1_001
        self.assertIn("non-contiguous boundary", validate_ayah_artifact(valid)[0])

    def test_validator_rejects_missing_ayahs_and_unassigned_audio(self) -> None:
        artifact = {
            "audio_duration_ms": 4_000,
            "expected_ayah_count": 3,
            "includes_bismillah": False,
            "ayahs": [
                {"ayah": 1, "start_ms": 100, "end_ms": 2_000},
                {"ayah": 3, "start_ms": 2_000, "end_ms": 3_900},
            ],
        }
        errors = validate_ayah_artifact(artifact)
        self.assertTrue(any("every ayah" in error for error in errors))
        self.assertIn("first segment must begin at 0 ms", errors)
        self.assertIn("last ayah must end at the audio duration", errors)


if __name__ == "__main__":
    unittest.main()
