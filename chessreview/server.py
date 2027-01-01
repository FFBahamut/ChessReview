#!/usr/bin/env python3
"""Local HTTP + SSE server for Post-Game PGN Review & Analysis.

Pure Python standard library backend. Spawns the external C++ UCI ChessEngine
binary in read-only fashion using the path configured in config.json (or via
CHESS_ENGINE_PATH / --engine).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import sys
import threading
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from .chess_core import ParsedGame, Position, parse_pgn
from .explainer import explain_move
from .uci_client import UCIClient

APP_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = APP_DIR / "web"
CONFIG_PATH = APP_DIR / "config.json"
CONFIG_EXAMPLE_PATH = APP_DIR / "config.example.json"
PLACEHOLDER_ENGINE_PATH = "/path/to/your/uci-engine"

DEFAULT_BUDGETS = [
    {"id": "fast", "label": "Fast", "movetimeMs": 150},
    {"id": "balanced", "label": "Balanced", "movetimeMs": 400},
    {"id": "deep", "label": "Deep", "movetimeMs": 1000},
]

STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/ui_logic.js": ("ui_logic.js", "application/javascript; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
}

FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    '<rect width="64" height="64" rx="14" fill="#2563eb"/>'
    '<text x="32" y="45" font-size="38" text-anchor="middle" fill="#ffffff">&#9822;</text>'
    "</svg>"
)


def friendly_no_engine_message() -> str:
    return (
        "No usable UCI chess engine was found. Choose one option:\n"
        "  1. ChessEngine (custom C++ engine): run ./scripts/setup_engine.sh\n"
        "  2. Stockfish: install it (e.g. 'brew install stockfish' on macOS or 'sudo apt install stockfish' on Debian/Ubuntu)\n"
        "Or point ChessReview at any UCI engine via --engine <path>, CHESS_ENGINE_PATH, or \"enginePath\" in config.json."
    )


def _is_executable_file(raw_path: str | Path | None) -> bool:
    if not raw_path:
        return False
    text = str(raw_path).strip()
    if not text or text == PLACEHOLDER_ENGINE_PATH:
        return False
    p = Path(text)
    return p.is_file() and os.access(p, os.X_OK)


def discover_engine(
    *,
    cli_engine: str | None = None,
    env_engine: str | None = None,
    config_engine: str | None = None,
    app_dir: Path | None = None,
    which_fn: Any = shutil.which,
) -> tuple[str | None, str | None]:
    """Return (executable_path, source_label) for the first usable UCI engine.

    Discovery priority:
      1. --engine CLI flag
      2. CHESS_ENGINE_PATH environment variable
      3. enginePath in config.json
      4. ./engines/ChessEngine/engine/build/engine
      5. ../ChessEngine/engine/build/engine (sibling repo)
      6. stockfish on PATH
    """
    base = app_dir if app_dir is not None else APP_DIR
    candidates: list[tuple[str | None, str]] = [
        (cli_engine, "--engine"),
        (env_engine, "CHESS_ENGINE_PATH"),
        (config_engine, "config.json"),
        (str(base / "engines" / "ChessEngine" / "engine" / "build" / "engine"), "engines/ChessEngine"),
        (str(base.parent / "ChessEngine" / "engine" / "build" / "engine"), "sibling ChessEngine"),
        (which_fn("stockfish") if callable(which_fn) else None, "stockfish on PATH"),
    ]
    for raw_path, label in candidates:
        if _is_executable_file(raw_path):
            return str(Path(str(raw_path).strip()).resolve()), label
    return None, None


def load_config() -> dict[str, Any]:
    cfg: dict[str, Any] = {
        "enginePath": "",
        "host": "127.0.0.1",
        "port": 8080,
        "hashMb": 32,
        "defaultMovetimeMs": 400,
        "budgets": DEFAULT_BUDGETS,
        "maxCacheEntries": 64,
    }
    config_file = CONFIG_PATH if CONFIG_PATH.is_file() else CONFIG_EXAMPLE_PATH
    if config_file.is_file():
        with config_file.open("r", encoding="utf-8") as fh:
            loaded = json.load(fh)
        if isinstance(loaded, dict):
            cfg.update(loaded)
    return cfg


def probe_engine_name(engine_path: str) -> tuple[bool, str | None, str | None]:
    if not engine_path or engine_path.strip() == PLACEHOLDER_ENGINE_PATH:
        return False, None, friendly_no_engine_message()
    path = Path(engine_path)
    if not path.is_file():
        return (
            False,
            None,
            f"Engine binary not found at {engine_path}. " + friendly_no_engine_message(),
        )
    if not os.access(path, os.X_OK):
        return False, None, f"Engine binary is not executable: {engine_path}"
    try:
        with UCIClient(path, timeout=5.0) as client:
            client.uci(timeout=5.0)
            client.isready(timeout=5.0)
            return True, client.id_name, None
    except Exception as exc:
        return False, None, f"Engine at {engine_path} did not respond to UCI: {exc}"


@dataclass
class AnalysisJob:
    job_id: str
    cache_key: str
    game: ParsedGame
    movetime_ms: int
    status: str = "running"  # 'running', 'done', 'cancelled', 'error'
    error_message: str | None = None
    cached: bool = False
    started_at: float = field(default_factory=time.monotonic)
    elapsed_ms: int = 0
    results: list[dict[str, Any]] = field(default_factory=list)
    cond: threading.Condition = field(default_factory=threading.Condition)
    cancel_event: threading.Event = field(default_factory=threading.Event)
    active_client: UCIClient | None = None

    def cancel(self) -> None:
        self.cancel_event.set()
        client = self.active_client
        if client is not None and client.alive:
            try:
                client.send("stop")
            except Exception:
                client.kill()
        with self.cond:
            if self.status == "running":
                self.status = "cancelled"
                self.elapsed_ms = int((time.monotonic() - self.started_at) * 1000)
            self.cond.notify_all()

    def snapshot(self) -> dict[str, Any]:
        with self.cond:
            return {
                "jobId": self.job_id,
                "status": self.status,
                "cached": self.cached,
                "error": self.error_message,
                "movetimeMs": self.movetime_ms,
                "completedPlies": len(self.results),
                "totalPlies": len(self.game.positions),
                "elapsedMs": self.elapsed_ms,
                "evaluations": list(self.results),
            }


def analyze_position_result(
    client: UCIClient,
    ply: int,
    fen: str,
    movetime_ms: int,
    cancel_check: Any,
) -> dict[str, Any] | None:
    pos = Position.from_fen(fen)
    status = pos.game_status()
    if status == "checkmate":
        winner = "b" if pos.turn == "w" else "w"
        return {
            "ply": ply,
            "evalCp": None,
            "mateIn": 0,
            "winner": winner,
            "bestMoveUci": None,
            "bestMoveSan": None,
            "pvSan": [],
            "pvUci": [],
            "depth": 0,
            "nps": 0,
            "timeMs": 0,
            "terminal": "checkmate",
        }
    if status in ("stalemate", "insufficient"):
        return {
            "ply": ply,
            "evalCp": 0,
            "mateIn": None,
            "winner": None,
            "bestMoveUci": None,
            "bestMoveSan": None,
            "pvSan": [],
            "pvUci": [],
            "depth": 0,
            "nps": 0,
            "timeMs": 0,
            "terminal": status,
        }

    go_res = client.analyze_fen(fen, movetime_ms=movetime_ms, cancel_check=cancel_check)
    if cancel_check():
        return None

    sign = 1 if pos.turn == "w" else -1
    info = go_res.info
    eval_cp: int | None = None
    mate_in: int | None = None
    if info is not None:
        if info.score_mate is not None:
            mate_in = info.score_mate * sign
        elif info.score_cp is not None:
            eval_cp = info.score_cp * sign

    best_uci = go_res.bestmove if go_res.bestmove and go_res.bestmove != "0000" else None
    best_san = pos.uci_to_san(best_uci) if best_uci else None
    pv_uci = list(info.pv) if info and info.pv else ([best_uci] if best_uci else [])
    if best_uci and (not pv_uci or pv_uci[0] != best_uci):
        pv_uci = [best_uci]
    pv_san = pos.pv_uci_to_san(pv_uci, max_plies=12)

    return {
        "ply": ply,
        "evalCp": eval_cp,
        "mateIn": mate_in,
        "winner": None,
        "bestMoveUci": best_uci,
        "bestMoveSan": best_san,
        "pvSan": pv_san,
        "pvUci": pv_uci[:12],
        "depth": info.depth if info else 0,
        "nps": info.nps if info else 0,
        "timeMs": info.time_ms if info else 0,
        "terminal": None,
    }


class ReviewManager:
    """Coordinates UCI analysis jobs, cancellation, and in-memory PGN caching."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.engine_path = str(config["enginePath"])
        self.hash_mb = int(config.get("hashMb", 32))
        self.default_movetime_ms = int(config.get("defaultMovetimeMs", 400))
        self.budgets = list(config.get("budgets", DEFAULT_BUDGETS))
        self.max_cache_entries = max(4, int(config.get("maxCacheEntries", 64)))

        self._lock = threading.Lock()
        self._cache: OrderedDict[str, list[dict[str, Any]]] = OrderedDict()
        self._jobs: dict[str, AnalysisJob] = {}
        self._active_job: AnalysisJob | None = None
        self._allowed_movetimes = {int(b["movetimeMs"]) for b in self.budgets}
        self._engine_ok, self._engine_name, self._engine_error = probe_engine_name(
            self.engine_path
        )

    def normalize_movetime(self, raw: Any) -> int:
        try:
            ms = int(raw)
        except (TypeError, ValueError):
            return self.default_movetime_ms
        if ms in self._allowed_movetimes:
            return ms
        return max(50, min(5000, ms))

    def config_payload(self) -> dict[str, Any]:
        with self._lock:
            cache_size = len(self._cache)
        return {
            "engineAvailable": self._engine_ok,
            "engineName": self._engine_name or "ChessEngine",
            "enginePath": self.engine_path,
            "engineError": self._engine_error,
            "defaultMovetimeMs": self.default_movetime_ms,
            "budgets": self.budgets,
            "cachedGames": cache_size,
        }

    def start_job(self, raw_pgn: str, movetime_ms: int | None = None) -> AnalysisJob:
        game = parse_pgn(raw_pgn)
        ms = self.normalize_movetime(movetime_ms)
        cache_key = f"{game.pgn_hash}:{ms}"

        old_job: AnalysisJob | None = None
        with self._lock:
            old_job = self._active_job
            cached_evals = self._cache.get(cache_key)
            if cached_evals is not None:
                self._cache.move_to_end(cache_key)

            job_id = uuid.uuid4().hex[:12]
            if cached_evals is not None:
                job = AnalysisJob(
                    job_id=job_id,
                    cache_key=cache_key,
                    game=game,
                    movetime_ms=ms,
                    status="done",
                    cached=True,
                    elapsed_ms=0,
                    results=list(cached_evals),
                )
                self._jobs[job_id] = job
                self._trim_jobs_locked()
                self._active_job = None
            else:
                job = AnalysisJob(
                    job_id=job_id,
                    cache_key=cache_key,
                    game=game,
                    movetime_ms=ms,
                    status="running",
                )
                self._jobs[job_id] = job
                self._trim_jobs_locked()
                self._active_job = job

        if old_job is not None and old_job.status == "running":
            old_job.cancel()

        if not job.cached:
            worker = threading.Thread(
                target=self._run_job,
                args=(job,),
                daemon=True,
                name=f"review-{job.job_id}",
            )
            worker.start()

        return job

    def _trim_jobs_locked(self) -> None:
        while len(self._jobs) > 24:
            oldest_key = next(iter(self._jobs))
            if self._active_job is not None and oldest_key == self._active_job.job_id:
                break
            del self._jobs[oldest_key]

    def get_job(self, job_id: str) -> AnalysisJob | None:
        with self._lock:
            return self._jobs.get(job_id)

    def cancel_job(self, job_id: str | None = None) -> bool:
        with self._lock:
            if job_id:
                target = self._jobs.get(job_id)
            else:
                target = self._active_job
        if target is None:
            return False
        target.cancel()
        return True

    def shutdown(self) -> None:
        with self._lock:
            active = self._active_job
            self._active_job = None
        if active is not None:
            active.cancel()
            client = active.active_client
            if client is not None:
                client.kill()

    def _run_job(self, job: AnalysisJob) -> None:
        client: UCIClient | None = None
        try:
            client = UCIClient(self.engine_path, timeout=10.0)
            job.active_client = client
            client.uci(timeout=5.0)
            self._engine_ok = True
            self._engine_name = client.id_name
            self._engine_error = None
            client.configure_for_analysis(hash_mb=self.hash_mb)
            client.ucinewgame()

            prev_entry: dict[str, Any] | None = None
            for ply, fen in enumerate(job.game.positions):
                if job.cancel_event.is_set():
                    break
                entry = analyze_position_result(
                    client=client,
                    ply=ply,
                    fen=fen,
                    movetime_ms=job.movetime_ms,
                    cancel_check=job.cancel_event.is_set,
                )
                if entry is None or job.cancel_event.is_set():
                    break
                if ply >= 1 and prev_entry is not None:
                    move_obj = job.game.moves[ply - 1]
                    try:
                        entry["explanation"] = explain_move(
                            fen_before=job.game.positions[ply - 1],
                            played_uci=move_obj.uci,
                            fen_after=fen,
                            prev_ev=prev_entry,
                            curr_ev=entry,
                        )
                    except Exception:
                        entry["explanation"] = None
                prev_entry = entry
                with job.cond:
                    job.results.append(entry)
                    job.cond.notify_all()

            elapsed_ms = int((time.monotonic() - job.started_at) * 1000)
            if job.cancel_event.is_set():
                with job.cond:
                    job.status = "cancelled"
                    job.elapsed_ms = elapsed_ms
                    job.cond.notify_all()
            else:
                with self._lock:
                    self._cache[job.cache_key] = list(job.results)
                    self._cache.move_to_end(job.cache_key)
                    while len(self._cache) > self.max_cache_entries:
                        self._cache.popitem(last=False)
                with job.cond:
                    job.status = "done"
                    job.elapsed_ms = elapsed_ms
                    job.cond.notify_all()
        except Exception as exc:
            elapsed_ms = int((time.monotonic() - job.started_at) * 1000)
            if not job.cancel_event.is_set():
                with job.cond:
                    job.status = "error"
                    job.error_message = str(exc)
                    job.elapsed_ms = elapsed_ms
                    job.cond.notify_all()
            else:
                with job.cond:
                    job.status = "cancelled"
                    job.elapsed_ms = elapsed_ms
                    job.cond.notify_all()
        finally:
            job.active_client = None
            if client is not None:
                if job.cancel_event.is_set():
                    client.kill()
                else:
                    client.close()
            with self._lock:
                if self._active_job is job:
                    self._active_job = None


def format_sse(event: str, payload: dict[str, Any]) -> bytes:
    data = json.dumps(payload, separators=(",", ":"))
    return f"event: {event}\ndata: {data}\n\n".encode("utf-8")


def make_handler(manager: ReviewManager) -> type[BaseHTTPRequestHandler]:
    class ReviewHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: object) -> None:
            # Keep terminal output quiet and readable
            sys.stderr.write(f"[ChessReview] {self.address_string()} - {format % args}\n")

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json_body(self) -> dict[str, Any]:
            length_raw = self.headers.get("Content-Length", "0")
            try:
                length = int(length_raw)
            except ValueError as exc:
                raise ValueError("Invalid Content-Length") from exc
            if length <= 0:
                return {}
            if length > 2 * 1024 * 1024:
                raise ValueError("Request payload too large (max 2MB)")
            raw = self.rfile.read(length)
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Expected JSON object")
            return data

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            if path == "/favicon.ico":
                body = FAVICON_SVG.encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "image/svg+xml; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if path in STATIC_FILES:
                filename, content_type = STATIC_FILES[path]
                file_path = WEB_DIR / filename
                if not file_path.is_file():
                    self.send_error(HTTPStatus.NOT_FOUND, "Static file not found")
                    return
                body = file_path.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(body)
                return

            if path == "/api/config":
                self._send_json(HTTPStatus.OK, manager.config_payload())
                return

            if path == "/api/review/status":
                qs = parse_qs(parsed.query)
                job_id = (qs.get("jobId") or [""])[0]
                job = manager.get_job(job_id)
                if job is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Job not found"})
                    return
                self._send_json(HTTPStatus.OK, job.snapshot())
                return

            if path == "/api/review/stream":
                qs = parse_qs(parsed.query)
                job_id = (qs.get("jobId") or [""])[0]
                job = manager.get_job(job_id)
                if job is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Job not found"})
                    return
                self._stream_job(job)
                return

            self.send_error(HTTPStatus.NOT_FOUND, "Not found")

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            if path == "/api/review/start":
                try:
                    payload = self._read_json_body()
                    pgn = str(payload.get("pgn", ""))
                    movetime_ms = payload.get("movetimeMs")
                    job = manager.start_job(pgn, movetime_ms=movetime_ms)
                except ValueError as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                    return
                except Exception as exc:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
                    return

                snap = job.snapshot()
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "jobId": job.job_id,
                        "cached": job.cached,
                        "status": snap["status"],
                        "movetimeMs": job.movetime_ms,
                        "game": job.game.to_dict(),
                        "evaluations": snap["evaluations"],
                    },
                )
                return

            if path == "/api/review/cancel":
                try:
                    payload = self._read_json_body()
                except ValueError:
                    payload = {}
                job_id = payload.get("jobId")
                cancelled = manager.cancel_job(str(job_id) if job_id else None)
                self._send_json(HTTPStatus.OK, {"cancelled": cancelled})
                return

            self.send_error(HTTPStatus.NOT_FOUND, "Not found")

        def _stream_job(self, job: AnalysisJob) -> None:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.send_header("X-Accel-Buffering", "no")
            self.end_headers()
            self.close_connection = True

            try:
                self.wfile.write(
                    format_sse(
                        "game",
                        {
                            "jobId": job.job_id,
                            "cached": job.cached,
                            "movetimeMs": job.movetime_ms,
                            "totalPlies": len(job.game.positions),
                        },
                    )
                )
                self.wfile.flush()

                sent = 0
                while True:
                    with job.cond:
                        while sent >= len(job.results) and job.status == "running":
                            job.cond.wait(timeout=0.5)
                            if sent >= len(job.results) and job.status == "running":
                                break
                        batch = job.results[sent:]
                        sent += len(batch)
                        status = job.status
                        err = job.error_message
                        elapsed_ms = job.elapsed_ms

                    if batch:
                        for entry in batch:
                            self.wfile.write(format_sse("eval", entry))
                        self.wfile.flush()
                    elif status == "running":
                        # SSE heartbeat comment to keep connection active
                        self.wfile.write(b": ping\n\n")
                        self.wfile.flush()
                        continue

                    if status != "running":
                        if status == "done":
                            self.wfile.write(
                                format_sse(
                                    "done",
                                    {
                                        "jobId": job.job_id,
                                        "cached": job.cached,
                                        "totalPlies": len(job.game.positions),
                                        "elapsedMs": elapsed_ms,
                                    },
                                )
                            )
                        elif status == "cancelled":
                            self.wfile.write(format_sse("cancelled", {"jobId": job.job_id}))
                        else:
                            self.wfile.write(
                                format_sse(
                                    "error",
                                    {"jobId": job.job_id, "message": err or "Analysis failed"},
                                )
                            )
                        self.wfile.flush()
                        return
            except (BrokenPipeError, ConnectionResetError, OSError):
                return

    return ReviewHandler


def main() -> int:
    cfg = load_config()
    parser = argparse.ArgumentParser(description="ChessReview — Local PGN Review Server")
    parser.add_argument("--host", default=cfg["host"], help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=int(cfg["port"]), help="Port (default: 8080)")
    parser.add_argument("--engine", default=None, help="Path to UCI engine binary")
    parser.add_argument("--engine-name", default=None, help="Optional display name for the engine")
    parser.add_argument(
        "--movetime",
        type=int,
        default=int(cfg["defaultMovetimeMs"]),
        help="Default movetime in ms",
    )
    args = parser.parse_args()

    found_engine, engine_source = discover_engine(
        cli_engine=args.engine,
        env_engine=os.environ.get("CHESS_ENGINE_PATH", "").strip() or None,
        config_engine=str(cfg.get("enginePath", "")).strip() or None,
        app_dir=APP_DIR,
    )

    cfg["host"] = args.host
    cfg["port"] = args.port
    cfg["enginePath"] = found_engine or ""
    cfg["defaultMovetimeMs"] = args.movetime

    manager = ReviewManager(cfg)
    if args.engine_name:
        manager._engine_name = args.engine_name
    try:
        server = ThreadingHTTPServer((cfg["host"], int(cfg["port"])), make_handler(manager))
    except OSError as exc:
        print(f"Error: could not bind to http://{cfg['host']}:{cfg['port']}: {exc}", file=sys.stderr)
        print("Try another port with --port 8090.", file=sys.stderr)
        return 1
    server.daemon_threads = True

    def handle_signal(signum: int, frame: Any) -> None:
        print("\n[ChessReview] Shutting down...")
        manager.shutdown()
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    print(f"ChessReview running at http://{cfg['host']}:{cfg['port']}")
    if manager._engine_ok:
        display_name = args.engine_name or manager._engine_name
        print(f"Engine: {display_name} ({cfg['enginePath']}) [via {engine_source}]")
    else:
        print(f"Engine: UNAVAILABLE\n{manager._engine_error}")
    try:
        server.serve_forever()
    finally:
        manager.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
