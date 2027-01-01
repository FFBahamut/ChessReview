"""Pure-logic unit tests for explainer mate phrasing and formatting helpers."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chessreview import chess_core  # noqa: E402
from chessreview import explainer  # noqa: E402


class ExplainerMateTextTest(unittest.TestCase):
    def test_missed_mate_text(self) -> None:
        game = chess_core.parse_pgn("1. f3 e5 2. g4 Nc6 *")
        exp = explainer.explain_move(
            fen_before=game.positions[3],
            played_uci="b8c6",
            fen_after=game.positions[4],
            prev_ev={"evalCp": None, "mateIn": -1, "bestMoveUci": "d8h4", "pvUci": ["d8h4"]},
            curr_ev={"evalCp": -180, "mateIn": None, "bestMoveUci": "e2e4", "pvUci": ["e2e4"]},
        )
        assert exp is not None
        self.assertEqual(exp["classKey"], "blunder")
        self.assertIn("Missed mate in 1", exp["headline"])

    def test_allowed_mate_text(self) -> None:
        game = chess_core.parse_pgn("1. f3 e5 2. g4 Qh4# 0-1")
        exp = explainer.explain_move(
            fen_before=game.positions[2],
            played_uci="g2g4",
            fen_after=game.positions[3],
            prev_ev={"evalCp": -120, "mateIn": None, "bestMoveUci": "e2e4", "pvUci": ["e2e4"]},
            curr_ev={"evalCp": None, "mateIn": -1, "bestMoveUci": "d8h4", "pvUci": ["d8h4"]},
        )
        assert exp is not None
        self.assertEqual(exp["classKey"], "blunder")
        self.assertIn("Allowed mate in 1", exp["headline"])


if __name__ == "__main__":
    unittest.main()
