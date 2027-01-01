"""Engine-free smoke tests for ChessReview."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chessreview import chess_core  # noqa: E402
from chessreview import explainer  # noqa: E402
from chessreview import server  # noqa: E402
from chessreview import uci_client  # noqa: E402

# Public-domain game: Paul Morphy vs Duke Karl / Count Isouard, Paris 1858 ("The Opera Game")
OPERA_GAME_PGN = """[Event "Paris Opera"]
[Site "Paris FRA"]
[Date "1858.11.02"]
[White "Paul Morphy"]
[Black "Duke Karl / Count Isouard"]
[Result "1-0"]

1. e4 e5 2. Nf3 d6 3. d4 Bg4 4. dxe5 Bxf3 5. Qxf3 dxe5 6. Bc4 Nf6
7. Qb3 Qe7 8. Nc3 c6 9. Bg5 b5 10. Nxb5 cxb5 11. Bxb5+ Nbd7
12. O-O-O Rd8 13. Rxd7 Rxd7 14. Rd1 Qe6 15. Bxd7+ Nxd7 16. Qb8+ Nxb8
17. Rd8# 1-0
"""


class ChessReviewSmokeTest(unittest.TestCase):
    def test_module_imports(self) -> None:
        self.assertTrue(hasattr(chess_core, "parse_pgn"))
        self.assertTrue(hasattr(explainer, "explain_move"))
        self.assertTrue(hasattr(uci_client, "UCIClient"))
        self.assertTrue(hasattr(server, "load_config"))

    def test_parse_public_domain_sample_game(self) -> None:
        game = chess_core.parse_pgn(OPERA_GAME_PGN)
        self.assertEqual(game.headers["White"], "Paul Morphy")
        self.assertEqual(game.result, "1-0")
        self.assertEqual(len(game.moves), 33)
        self.assertEqual(len(game.positions), 34)
        self.assertEqual(game.moves[0].san, "e4")
        self.assertEqual(game.moves[-1].san, "Rd8#")
        self.assertTrue(game.moves[-1].is_checkmate)

    def test_explain_checkmate_without_engine(self) -> None:
        game = chess_core.parse_pgn(OPERA_GAME_PGN)
        last = game.moves[-1]
        exp = explainer.explain_move(
            fen_before=game.positions[-2],
            played_uci=last.uci,
            fen_after=game.positions[-1],
            prev_ev={"evalCp": None, "mateIn": 1, "bestMoveUci": last.uci, "pvUci": [last.uci]},
            curr_ev={"evalCp": None, "mateIn": 0, "winner": "w", "terminal": "checkmate"},
        )
        self.assertIsNotNone(exp)
        assert exp is not None
        self.assertEqual(exp["classKey"], "best")
        self.assertIn("checkmate", exp["headline"].lower())

    def test_config_fallback_without_config_json(self) -> None:
        missing = ROOT / "__does_not_exist_config__.json"
        with mock.patch.object(server, "CONFIG_PATH", missing):
            with mock.patch.dict(os.environ, {"CHESS_ENGINE_PATH": ""}, clear=False):
                cfg = server.load_config()
        self.assertEqual(cfg["host"], "127.0.0.1")
        self.assertIn("enginePath", cfg)


if __name__ == "__main__":
    unittest.main()
