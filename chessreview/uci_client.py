"""Subprocess wrapper for communicating with a UCI chess engine.

Adapted from ChessEngine/tools/uci_client.py (read-only reuse).
Uses only the Python standard library.
"""

from __future__ import annotations

import os
import selectors
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable


@dataclass
class SearchInfo:
    depth: int = 0
    seldepth: int = 0
    score_cp: int | None = None
    score_mate: int | None = None
    nodes: int = 0
    nps: int = 0
    time_ms: int = 0
    pv: list[str] = field(default_factory=list)
    raw: str = ""


@dataclass
class GoResult:
    bestmove: str
    ponder: str | None = None
    info: SearchInfo | None = None
    info_lines: list[SearchInfo] = field(default_factory=list)


def parse_info_line(line: str) -> SearchInfo:
    tokens = line.split()
    info = SearchInfo(raw=line)
    i = 1
    while i < len(tokens):
        tok = tokens[i]
        if tok == "depth" and i + 1 < len(tokens):
            info.depth = int(tokens[i + 1])
            i += 2
        elif tok == "seldepth" and i + 1 < len(tokens):
            info.seldepth = int(tokens[i + 1])
            i += 2
        elif tok == "score" and i + 2 < len(tokens):
            kind = tokens[i + 1]
            val = int(tokens[i + 2])
            if kind == "cp":
                info.score_cp = val
                info.score_mate = None
            elif kind == "mate":
                info.score_mate = val
                info.score_cp = None
            i += 3
        elif tok == "nodes" and i + 1 < len(tokens):
            info.nodes = int(tokens[i + 1])
            i += 2
        elif tok == "nps" and i + 1 < len(tokens):
            info.nps = int(tokens[i + 1])
            i += 2
        elif tok == "time" and i + 1 < len(tokens):
            info.time_ms = int(tokens[i + 1])
            i += 2
        elif tok == "pv":
            info.pv = tokens[i + 1 :]
            break
        else:
            i += 1
    return info


class UCIClient:
    """Thread-safe, cancellable UCI subprocess wrapper using stdlib only."""

    def __init__(self, engine_path: str | Path, timeout: float = 10.0) -> None:
        self.engine_path = str(engine_path)
        self.timeout = timeout
        if not Path(self.engine_path).is_file():
            raise FileNotFoundError(f"UCI engine binary not found: {self.engine_path}")
        self.proc = subprocess.Popen(
            [self.engine_path],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
        )
        self._read_buf = bytearray()
        self._stderr_chunks: list[bytes] = []
        self._stderr_bytes = 0
        self._stderr_lock = threading.Lock()
        self._stderr_thread = threading.Thread(
            target=self._drain_stderr,
            daemon=True,
            name="uci-stderr-drain",
        )
        self._stderr_thread.start()
        self._write_lock = threading.Lock()
        self._closed = False
        self.id_name = "UCI Engine"
        self.id_author: str | None = None
        self.options: list[str] = []

    def _drain_stderr(self) -> None:
        stderr = self.proc.stderr
        if stderr is None:
            return
        try:
            while True:
                chunk = stderr.read(4096)
                if not chunk:
                    break
                with self._stderr_lock:
                    self._stderr_chunks.append(chunk)
                    self._stderr_bytes += len(chunk)
                    while self._stderr_bytes > 4096 and self._stderr_chunks:
                        dropped = self._stderr_chunks.pop(0)
                        self._stderr_bytes -= len(dropped)
        except Exception:
            pass

    def _format_exit_error(self, base: str) -> str:
        code = self.proc.poll()
        with self._stderr_lock:
            err_text = b"".join(self._stderr_chunks).decode("utf-8", errors="replace").strip()
        parts = [base]
        if code is not None:
            parts.append(f"(exit code {code})")
        if err_text:
            parts.append(f"stderr: {err_text[-400:]}")
        return " ".join(parts)

    def __enter__(self) -> UCIClient:
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.close()

    @property
    def alive(self) -> bool:
        return not self._closed and self.proc.poll() is None

    def send(self, command: str) -> None:
        with self._write_lock:
            if self._closed or self.proc.stdin is None or self.proc.poll() is not None:
                raise RuntimeError("UCIClient is not running")
            self.proc.stdin.write((command + "\n").encode("utf-8"))
            self.proc.stdin.flush()

    def try_readline(self, poll_timeout: float = 0.1) -> str | None:
        """Read one line, waiting at most poll_timeout seconds.

        Returns None if no complete line arrived during this poll tick.
        Raises EOFError (with exit code / stderr if available) if the engine exits.
        """
        if self.proc.stdout is None:
            raise RuntimeError("Engine stdout unavailable")

        nl_idx = self._read_buf.find(b"\n")
        if nl_idx != -1:
            raw_line = bytes(self._read_buf[:nl_idx])
            del self._read_buf[: nl_idx + 1]
            return raw_line.decode("utf-8", errors="replace").rstrip("\r")

        fd = self.proc.stdout.fileno()
        deadline = time.monotonic() + max(0.0, poll_timeout)

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None

            sel = selectors.DefaultSelector()
            sel.register(fd, selectors.EVENT_READ)
            try:
                events = sel.select(timeout=remaining)
            finally:
                sel.close()

            if not events:
                return None

            chunk = os.read(fd, 4096)
            if not chunk:
                if self._read_buf:
                    raw_line = bytes(self._read_buf)
                    self._read_buf.clear()
                    return raw_line.decode("utf-8", errors="replace").rstrip("\r")
                raise EOFError(self._format_exit_error("Engine process closed stdout unexpectedly"))
            self._read_buf.extend(chunk)

            nl_idx = self._read_buf.find(b"\n")
            if nl_idx != -1:
                raw_line = bytes(self._read_buf[:nl_idx])
                del self._read_buf[: nl_idx + 1]
                return raw_line.decode("utf-8", errors="replace").rstrip("\r")

    def readline(self, timeout: float | None = None) -> str:
        wait = self.timeout if timeout is None else timeout
        deadline = time.monotonic() + wait

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(
                    self._format_exit_error(f"Timed out after {wait:.2f}s waiting for engine output")
                )
            line = self.try_readline(poll_timeout=min(remaining, 0.25))
            if line is not None:
                return line

    def read_until(self, prefix: str, timeout: float | None = None) -> list[str]:
        wait = self.timeout if timeout is None else timeout
        deadline = time.monotonic() + wait
        lines: list[str] = []
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(
                    self._format_exit_error(
                        f"Timed out after {wait:.2f}s waiting for '{prefix}' from engine"
                    )
                )
            line = self.try_readline(poll_timeout=min(remaining, 0.25))
            if line is None:
                continue
            lines.append(line)
            if line == prefix or line.startswith(prefix + " "):
                return lines

    def uci(self, timeout: float = 5.0) -> list[str]:
        self.send("uci")
        lines = self.read_until("uciok", timeout=timeout)
        self.options = []
        for line in lines:
            if line.startswith("id name "):
                self.id_name = line[len("id name ") :].strip()
            elif line.startswith("id author "):
                self.id_author = line[len("id author ") :].strip()
            elif line.startswith("option "):
                self.options.append(line)
        return lines

    def isready(self, timeout: float = 5.0) -> None:
        self.send("isready")
        self.read_until("readyok", timeout=timeout)

    def ucinewgame(self, timeout: float = 5.0) -> None:
        self.send("ucinewgame")
        self.isready(timeout=timeout)

    def setoption(self, name: str, value: object) -> None:
        if isinstance(value, bool):
            val_str = "true" if value else "false"
        else:
            val_str = str(value)
        self.send(f"setoption name {name} value {val_str}")

    def configure_for_analysis(self, hash_mb: int = 32) -> None:
        option_names = {
            line.split(" name ", 1)[1].split(" type ", 1)[0]
            for line in self.options
            if " name " in line and " type " in line
        }
        if "Threads" in option_names:
            self.setoption("Threads", 1)
        if "Hash" in option_names:
            self.setoption("Hash", max(1, min(1024, hash_mb)))
        if "UCI_LimitStrength" in option_names:
            self.setoption("UCI_LimitStrength", False)
        if "Skill Level" in option_names:
            self.setoption("Skill Level", 20)
        self.isready()

    def position(self, fen: str, moves: list[str] | None = None) -> None:
        cmd = f"position fen {fen}"
        if moves:
            cmd += " moves " + " ".join(moves)
        self.send(cmd)

    def analyze_fen(
        self,
        fen: str,
        movetime_ms: int,
        cancel_check: Callable[[], bool] | None = None,
        timeout: float | None = None,
    ) -> GoResult:
        self.position(fen)
        self.send(f"go movetime {max(10, int(movetime_ms))}")

        wait = timeout if timeout is not None else max(6.0, movetime_ms / 1000.0 + 5.0)
        deadline = time.monotonic() + wait
        info_lines: list[SearchInfo] = []
        bestmove = "0000"
        ponder: str | None = None
        stop_sent = False

        while True:
            if not stop_sent and cancel_check is not None and cancel_check():
                try:
                    self.send("stop")
                except Exception:
                    self.kill()
                    raise
                stop_sent = True
                # Give engine a short grace period to answer bestmove after stop.
                deadline = min(deadline, time.monotonic() + 1.5)

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                self.kill()
                if stop_sent:
                    return GoResult(bestmove="0000", info=info_lines[-1] if info_lines else None, info_lines=info_lines)
                raise TimeoutError(
                    self._format_exit_error(f"Engine search timed out after {wait:.2f}s waiting for 'bestmove'")
                )

            line = self.try_readline(poll_timeout=min(remaining, 0.1))
            if line is None:
                continue
            if line.startswith("info "):
                parsed = parse_info_line(line)
                if parsed.score_cp is not None or parsed.score_mate is not None or parsed.pv:
                    info_lines.append(parsed)
            elif line.startswith("bestmove"):
                parts = line.split()
                if len(parts) >= 2:
                    bestmove = parts[1]
                if len(parts) >= 4 and parts[2] == "ponder":
                    ponder = parts[3]
                break

        # Keep the last info that carries a score (or the very last info line).
        chosen_info: SearchInfo | None = None
        for entry in reversed(info_lines):
            if entry.score_cp is not None or entry.score_mate is not None:
                chosen_info = entry
                break
        if chosen_info is None and info_lines:
            chosen_info = info_lines[-1]

        return GoResult(
            bestmove=bestmove,
            ponder=ponder,
            info=chosen_info,
            info_lines=info_lines,
        )

    def kill(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self.proc.kill()
            self.proc.wait(timeout=1.5)
        except Exception:
            pass
        for stream in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
            if stream is not None and not stream.closed:
                try:
                    stream.close()
                except Exception:
                    pass

    def quit(self) -> None:
        if self._closed:
            return
        try:
            self.send("quit")
            self.proc.wait(timeout=1.5)
        except Exception:
            try:
                self.proc.kill()
                self.proc.wait(timeout=1.5)
            except Exception:
                pass
        finally:
            self._closed = True
            for stream in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
                if stream is not None and not stream.closed:
                    try:
                        stream.close()
                    except Exception:
                        pass

    def close(self) -> None:
        self.quit()
