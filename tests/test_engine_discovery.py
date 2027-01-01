"""Unit tests for engine discovery priority and setup_engine.sh --dry-run."""

from __future__ import annotations

import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chessreview import server  # noqa: E402


def _make_exec(path: Path, executable: bool = True) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\necho uciok\n", encoding="utf-8")
    mode = stat.S_IRUSR | stat.S_IWUSR | (stat.S_IXUSR if executable else 0)
    os.chmod(path, mode)
    return path


class EngineDiscoveryTest(unittest.TestCase):
    def test_full_priority_order(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            app_dir = base / "ChessReview"
            cli = _make_exec(base / "cli_engine")
            env = _make_exec(base / "env_engine")
            cfg = _make_exec(base / "cfg_engine")
            local = _make_exec(app_dir / "engines" / "ChessEngine" / "engine" / "build" / "engine")
            sibling = _make_exec(base / "ChessEngine" / "engine" / "build" / "engine")
            sf = _make_exec(base / "bin" / "stockfish")
            which_sf = lambda name: str(sf) if name == "stockfish" else None

            # 1. --engine wins
            p, src = server.discover_engine(cli_engine=str(cli), env_engine=str(env), config_engine=str(cfg), app_dir=app_dir, which_fn=which_sf)
            self.assertEqual(p, str(cli.resolve()))
            self.assertEqual(src, "--engine")

            # 2. CHESS_ENGINE_PATH wins
            p, src = server.discover_engine(cli_engine=None, env_engine=str(env), config_engine=str(cfg), app_dir=app_dir, which_fn=which_sf)
            self.assertEqual(p, str(env.resolve()))
            self.assertEqual(src, "CHESS_ENGINE_PATH")

            # 3. config.json wins
            p, src = server.discover_engine(cli_engine=None, env_engine=None, config_engine=str(cfg), app_dir=app_dir, which_fn=which_sf)
            self.assertEqual(p, str(cfg.resolve()))
            self.assertEqual(src, "config.json")

            # 4. ./engines/ChessEngine wins
            p, src = server.discover_engine(cli_engine=None, env_engine=None, config_engine=None, app_dir=app_dir, which_fn=which_sf)
            self.assertEqual(p, str(local.resolve()))
            self.assertEqual(src, "engines/ChessEngine")

            # 5. sibling ../ChessEngine wins
            local.unlink()
            p, src = server.discover_engine(cli_engine=None, env_engine=None, config_engine=None, app_dir=app_dir, which_fn=which_sf)
            self.assertEqual(p, str(sibling.resolve()))
            self.assertEqual(src, "sibling ChessEngine")

            # 6. stockfish on PATH wins
            sibling.unlink()
            p, src = server.discover_engine(cli_engine=None, env_engine=None, config_engine=None, app_dir=app_dir, which_fn=which_sf)
            self.assertEqual(p, str(sf.resolve()))
            self.assertEqual(src, "stockfish on PATH")

    def test_skips_non_executable_and_placeholder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            app_dir = base / "ChessReview"
            non_exec = _make_exec(base / "not_exec_engine", executable=False)
            sf = _make_exec(base / "bin" / "stockfish", executable=True)
            which_sf = lambda name: str(sf) if name == "stockfish" else None

            p, src = server.discover_engine(
                cli_engine=str(non_exec),
                env_engine=server.PLACEHOLDER_ENGINE_PATH,
                config_engine=str(non_exec),
                app_dir=app_dir,
                which_fn=which_sf,
            )
            self.assertEqual(p, str(sf.resolve()))
            self.assertEqual(src, "stockfish on PATH")

    def test_nothing_found_gives_friendly_message(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp) / "ChessReview"
            p, src = server.discover_engine(
                cli_engine=None,
                env_engine=None,
                config_engine=server.PLACEHOLDER_ENGINE_PATH,
                app_dir=app_dir,
                which_fn=lambda _: None,
            )
            self.assertIsNone(p)
            self.assertIsNone(src)
            ok, name, err = server.probe_engine_name("")
            self.assertFalse(ok)
            self.assertIsNone(name)
            assert err is not None
            self.assertIn("setup_engine.sh", err)
            self.assertIn("Stockfish", err)
            self.assertIn("--engine", err)

    def test_setup_script_dry_run_creates_no_files(self) -> None:
        script = ROOT / "scripts" / "setup_engine.sh"
        engines_dir = ROOT / "engines"
        existed_before = engines_dir.exists()
        proc = subprocess.run(
            ["bash", str(script), "--dry-run"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertIn("git clone", proc.stdout.lower().replace("clone repository:", "git clone"))
        self.assertIn("make -C ./engines/ChessEngine/engine", proc.stdout)
        self.assertIn("uciok", proc.stdout)
        self.assertIn("readyok", proc.stdout)
        self.assertEqual(engines_dir.exists(), existed_before)


if __name__ == "__main__":
    unittest.main()
