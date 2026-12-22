from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from anki_export import quran_data as qd  # noqa: E402
from anki_export.recitation_templates import FRONT_TEMPLATE  # noqa: E402
from generate_recitation_cards import assign_contiguous_boundaries, build_timeline  # noqa: E402


class QuranDataContextTests(unittest.TestCase):
    def assert_context_segments(
        self, quarter_hizb_id: int, expected: list[tuple[int, int, int]]
    ) -> None:
        segments = qd.segments_for_qh_with_context(quarter_hizb_id)
        actual = [
            (segment.surah_number, segment.start_ayah, segment.end_ayah)
            for segment in segments
        ]
        self.assertEqual(actual, expected)
        self.assertEqual(
            [segment.seg_idx for segment in segments],
            list(range(len(segments))),
        )

    def test_target_segments_remain_unexpanded(self) -> None:
        self.assertEqual(
            qd.segments_for_qh(2),
            [qd.Segment(surah_number=2, start_ayah=26, end_ayah=43, seg_idx=0)],
        )

    def test_same_surah_context_and_hizb_transition(self) -> None:
        self.assert_context_segments(2, [(2, 25, 44)])
        self.assert_context_segments(4, [(2, 59, 75)])
        self.assert_context_segments(5, [(2, 74, 92)])

    def test_context_crosses_surah_boundaries(self) -> None:
        self.assert_context_segments(20, [(2, 282, 286), (3, 1, 15)])
        self.assert_context_segments(30, [(3, 185, 200), (4, 1, 1)])
        self.assert_context_segments(31, [(3, 200, 200), (4, 1, 12)])

    def test_first_qh_clips_at_start_of_quran(self) -> None:
        self.assert_context_segments(1, [(1, 1, 7), (2, 1, 26)])

    def test_last_qh_clips_at_end_of_quran(self) -> None:
        self.assertEqual(qd.SURAH_AYAH_COUNTS[106:], [7, 3, 6, 3, 5, 4, 5, 6])
        self.assertEqual(sum(qd.SURAH_AYAH_COUNTS), 6236)
        self.assert_context_segments(
            240,
            [
                (100, 8, 11),
                (101, 1, 11),
                (102, 1, 8),
                (103, 1, 3),
                (104, 1, 9),
                (105, 1, 5),
                (106, 1, 4),
                (107, 1, 7),
                (108, 1, 3),
                (109, 1, 6),
                (110, 1, 3),
                (111, 1, 5),
                (112, 1, 4),
                (113, 1, 5),
                (114, 1, 6),
            ],
        )

    def test_invalid_qh_ids_are_rejected(self) -> None:
        for quarter_hizb_id in (0, 241):
            with self.subTest(quarter_hizb_id=quarter_hizb_id):
                with self.assertRaises(ValueError):
                    qd.segments_for_qh_with_context(quarter_hizb_id)


class QuranAnkiPackageTests(unittest.TestCase):
    def test_template_supports_cumulative_page_playback(self) -> None:
        self.assertIn("Play page through this ayah", FRONT_TEMPLATE)
        self.assertIn("timeline[current.start]", FRONT_TEMPLATE)
        self.assertIn("startRound(parseInt(scrubber.value, 10), true)", FRONT_TEMPLATE)

    def test_template_supports_toggleable_ayah_and_page_repetition(self) -> None:
        self.assertIn("Repeat this ayah", FRONT_TEMPLATE)
        self.assertIn("Repeat page through this ayah", FRONT_TEMPLATE)
        self.assertIn("var REPEAT_PASSES = 7", FRONT_TEMPLATE)
        self.assertIn("repeatRemaining -= 1", FRONT_TEMPLATE)
        self.assertIn("Stop repeating ayah", FRONT_TEMPLATE)
        self.assertNotIn("Repeat 7", FRONT_TEMPLATE)

    def test_full_playback_tracks_ayah_and_pauses_after_contextual_replay(self) -> None:
        self.assertIn("phase === 'replay-from-full'", FRONT_TEMPLATE)
        self.assertIn("phase = 'full-paused'", FRONT_TEMPLATE)
        self.assertIn("Press the audio player to continue full playback", FRONT_TEMPLATE)
        self.assertIn("scrubber.value = currentIndex", FRONT_TEMPLATE)

    def test_native_pause_reveals_mushaf_and_resume_hides_it(self) -> None:
        self.assertIn("audio.addEventListener('pause'", FRONT_TEMPLATE)
        self.assertIn("revealPausedPassage()", FRONT_TEMPLATE)
        self.assertIn("suppressPauseReveal", FRONT_TEMPLATE)
        self.assertIn("textEl.classList.add('is-hidden')", FRONT_TEMPLATE)

    def test_generator_packages_context_under_existing_guid(self) -> None:
        try:
            import genanki  # noqa: F401
        except ImportError:
            self.skipTest("genanki is not installed")

        with tempfile.TemporaryDirectory() as temp_dir_name:
            temp_dir = Path(temp_dir_name)
            output = temp_dir / "qh2.apkg"
            subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(REPO_ROOT / "scripts" / "generate_anki_cards.py"),
                    "--qh-start",
                    "2",
                    "--qh-end",
                    "2",
                    "--no-audio",
                    "--no-mushaf",
                    "--allow-word-boundary-fallback",
                    "--out",
                    str(output),
                ],
                cwd=REPO_ROOT,
                check=True,
                capture_output=True,
                text=True,
            )

            collection_path = temp_dir / "collection.anki2"
            with zipfile.ZipFile(output) as package:
                collection_path.write_bytes(package.read("collection.anki2"))

            with sqlite3.connect(collection_path) as collection:
                rows = collection.execute("SELECT guid, flds FROM notes").fetchall()

            self.assertEqual(len(rows), 1)
            guid, raw_fields = rows[0]
            fields = raw_fields.split("\x1f")
            card_data = json.loads(fields[2])
            ayahs = card_data["ayahs"]
            self.assertEqual(guid, "sSkVEfS8ui")
            self.assertEqual(fields[0], "2")
            self.assertEqual([ayah["number"] for ayah in ayahs], list(range(26, 44)))
            self.assertEqual({ayah["page"] for ayah in ayahs}, {0})

    def test_recitation_timeline_plays_new_ayah_and_accumulates_page_pause(self) -> None:
        timeline = build_timeline(
            [
                {"surah": 1, "page": 1, "start_ms": 1_000, "end_ms": 1_500},
                {"surah": 1, "page": 1, "start_ms": 1_600, "end_ms": 2_600},
                {"surah": 1, "page": 2, "start_ms": 2_700, "end_ms": 3_200},
            ]
        )
        self.assertEqual(len(timeline), 3)
        self.assertEqual([item["start"] for item in timeline], [0, 0, 2])
        self.assertEqual([item["through"] for item in timeline], [1, 2, 3])
        self.assertEqual([item["recite_ms"] for item in timeline], [850, 1_950, 750])
        self.assertEqual(timeline[1]["audio_start_ms"], 850)
        self.assertEqual(timeline[1]["audio_end_ms"], 1_950)
        self.assertEqual(
            [item["audio_end_ms"] for item in timeline[:-1]],
            [item["audio_start_ms"] for item in timeline[1:]],
        )

    def test_contiguous_boundaries_fill_gaps_and_split_overlaps(self) -> None:
        ayahs = [
            {"surah": 1, "start_ms": 1_000, "end_ms": 1_500},
            {"surah": 1, "start_ms": 2_000, "end_ms": 3_000},
            {"surah": 1, "start_ms": 2_800, "end_ms": 4_000},
        ]
        assign_contiguous_boundaries(ayahs)
        self.assertEqual(ayahs[0]["playback_end_ms"], 2_000)
        self.assertEqual(ayahs[1]["playback_start_ms"], 2_000)
        self.assertEqual(ayahs[1]["playback_end_ms"], 2_900)
        self.assertEqual(ayahs[2]["playback_start_ms"], 2_900)

    def test_direct_ayah_boundaries_do_not_add_audio_outside_the_recording(self) -> None:
        ayahs = [
            {"surah": 1, "start_ms": 0, "end_ms": 1_000, "boundary_strategy": "canonical_ctc_ayah"},
            {"surah": 1, "start_ms": 1_000, "end_ms": 2_000, "boundary_strategy": "canonical_ctc_ayah"},
        ]
        assign_contiguous_boundaries(ayahs)
        self.assertEqual(ayahs[0]["playback_start_ms"], 0)
        self.assertEqual(ayahs[-1]["playback_end_ms"], 2_000)

    def test_recitation_generator_reuses_existing_model_and_guid(self) -> None:
        try:
            import genanki  # noqa: F401
        except ImportError:
            self.skipTest("genanki is not installed")

        with tempfile.TemporaryDirectory() as temp_dir_name:
            temp_dir = Path(temp_dir_name)
            output = temp_dir / "recitation-qh2.apkg"
            subprocess.run(
                [
                    sys.executable, "-B",
                    str(REPO_ROOT / "scripts" / "generate_recitation_cards.py"),
                    "--qh-start", "2", "--qh-end", "2", "--no-audio",
                    "--no-mushaf",
                    "--allow-word-boundary-fallback",
                    "--out", str(output),
                ],
                cwd=REPO_ROOT,
                check=True,
                capture_output=True,
                text=True,
            )
            collection_path = temp_dir / "recitation.anki2"
            with zipfile.ZipFile(output) as package:
                collection_path.write_bytes(package.read("collection.anki2"))
            with sqlite3.connect(collection_path) as collection:
                rows = collection.execute("SELECT guid, mid, flds FROM notes").fetchall()
            self.assertEqual(len(rows), 1)
            guid, model_id, raw_fields = rows[0]
            fields = raw_fields.split("\x1f")
            card_data = json.loads(fields[2])
            ayahs = card_data["ayahs"]
            timeline = card_data["timeline"]
            self.assertEqual(guid, "sSkVEfS8ui")
            self.assertEqual(model_id, 1607392837)
            self.assertEqual([ayah["number"] for ayah in ayahs], list(range(26, 44)))
            self.assertEqual(len(timeline), 18)


if __name__ == "__main__":
    unittest.main()
