#!/usr/bin/env python3
"""Generate a pure-SVG animated demo (docs/images/chessreview-demo.svg) from a
real ChessReview analysis snapshot (docs/data/sample-review.json).

Two modes:
  --analyze   Discover a local UCI engine via ChessReview's own discovery logic,
              analyze the built-in fake SAMPLE_PGN at the "Balanced" budget
              (400 ms/pos), and write docs/data/sample-review.json.
              NOTE: Engine search is time-based and non-deterministic; never
              re-analyze automatically. Run --analyze only when refreshing the
              committed snapshot.
  (default)   Read docs/data/sample-review.json (no engine required) and emit
              docs/images/chessreview-demo.svg, then self-check that ply count,
              classification counts, and accuracy values match the JSON.

Uses only the Python standard library and ChessReview's own modules.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chessreview import chess_core  # noqa: E402
from chessreview import explainer  # noqa: E402
from chessreview import server  # noqa: E402
from chessreview import uci_client  # noqa: E402

DATA_PATH = ROOT / "docs" / "data" / "sample-review.json"
SVG_PATH = ROOT / "docs" / "images" / "chessreview-demo.svg"
STYLES_PATH = ROOT / "web" / "styles.css"
APP_JS_PATH = ROOT / "web" / "app.js"

TOTAL_DURATION_S = 28.0
PSEUDO_MATE_GUARD = 9000


def parse_css_vars(styles_text: str) -> dict[str, str]:
    """Extract dark-theme and green-board CSS custom properties from styles.css."""
    vars_map: dict[str, str] = {}
    blocks = re.findall(
        r'(?:html\[data-theme="dark"\]|html\[data-board="green"\]|:root)\s*\{([^}]+)\}',
        styles_text,
    )
    for block in blocks:
        for m in re.finditer(r"--([a-z0-9-]+)\s*:\s*([^;]+);", block):
            vars_map[m.group(1)] = m.group(2).strip()
    return vars_map


def extract_sample_pgn(app_js_text: str) -> str:
    m = re.search(r"const SAMPLE_PGN = `([^`]+)`;", app_js_text, re.DOTALL)
    if not m:
        raise RuntimeError("Could not find SAMPLE_PGN in app.js")
    return m.group(1).strip()


def extract_class_meta(app_js_text: str) -> dict[str, dict[str, str]]:
    m = re.search(r"const CLASS_META = \{([^}]+(?:\{[^}]*\}[^}]*)+)\};", app_js_text, re.DOTALL)
    if not m:
        raise RuntimeError("Could not find CLASS_META in app.js")
    meta: dict[str, dict[str, str]] = {}
    for entry in re.finditer(
        r'(\w+):\s*\{\s*key:\s*"([^"]+)",\s*label:\s*"([^"]+)",\s*symbol:\s*"([^"]+)",\s*badgeText:\s*"([^"]+)"\s*\}',
        m.group(1),
    ):
        key = entry.group(2)
        meta[key] = {
            "key": key,
            "label": entry.group(3),
            "symbol": entry.group(4),
            "badgeText": entry.group(5),
        }
    return meta


def extract_piece_defs(app_js_text: str) -> dict[str, str]:
    """Mirror app.js buildPieceSvg() paths cleanly into SVG <g> definitions."""
    m = re.search(r"function buildPieceSvg\(ch\)\s*\{(.*?)\n  \}", app_js_text, re.DOTALL)
    if not m:
        raise RuntimeError("Could not locate buildPieceSvg() in app.js")
    src = m.group(1)
    piece_bodies: dict[str, str] = {}
    for ptype in ("p", "r", "n", "b", "q", "k"):
        pat = rf'(?:if|else if)\s*\(t === "{ptype}"\)\s*\{{(.*?)\n    \}}'
        bm = re.search(pat, src, re.DOTALL)
        if not bm:
            raise RuntimeError(f"Could not extract SVG body for piece '{ptype}' from app.js")
        parts = re.findall(r"`([^`]+)`", bm.group(1))
        body = "".join(parts)
        assert len(body) > 40, f"Extracted SVG body for '{ptype}' is unexpectedly empty"
        piece_bodies[ptype] = body

    defs: dict[str, str] = {}
    for is_white in (True, False):
        fill = "#f8fafc" if is_white else "#1f2937"
        stroke = "#1e293b" if is_white else "#0f172a"
        detail = "#1e293b" if is_white else "#cbd5e1"
        for ptype, body in piece_bodies.items():
            ch = ptype.upper() if is_white else ptype
            rendered = (
                body.replace("${fill}", fill)
                .replace("${stroke}", stroke)
                .replace("${detail}", detail)
            )
            defs[ch] = rendered
    return defs


def format_eval_display(ev: dict[str, Any] | None) -> str:
    if not ev:
        return "—"
    if ev.get("terminal") == "checkmate":
        return "1-0" if ev.get("winner") == "w" else "0-1"
    mate_in = ev.get("mateIn")
    if mate_in is not None:
        if mate_in == 0:
            return "#"
        return f"M{abs(mate_in)}" if mate_in > 0 else f"-M{abs(mate_in)}"
    cp = ev.get("evalCp")
    if cp is not None:
        if abs(cp) >= PSEUDO_MATE_GUARD:
            return "M" if cp > 0 else "-M"
        pawns = cp / 100.0
        fixed = f"{pawns:.1f}"
        if fixed in ("-0.0", "0.0"):
            return "0.0"
        return f"+{fixed}" if pawns > 0 else fixed
    return "0.0"


def eval_to_graph_pct(ev: dict[str, Any] | None) -> float:
    if not ev:
        return 50.0
    if ev.get("terminal") == "checkmate":
        return 98.0 if ev.get("winner") == "w" else 2.0
    mate_in = ev.get("mateIn")
    if mate_in is not None:
        if mate_in == 0:
            return 98.0 if ev.get("winner") == "w" else 2.0
        return 98.0 if mate_in > 0 else 2.0
    cp = ev.get("evalCp")
    if cp is not None:
        if abs(cp) >= PSEUDO_MATE_GUARD:
            return 98.0 if cp > 0 else 2.0
        return max(4.0, min(96.0, 50.0 + 46.0 * math.tanh(cp / 400.0)))
    return 50.0


def move_accuracy_from_cpl(cp_loss: float, matched_best: bool) -> float:
    if matched_best:
        return 100.0
    cpl = max(0.0, float(cp_loss))
    if cpl >= PSEUDO_MATE_GUARD:
        cpl = 600.0
    else:
        cpl = min(600.0, cpl)
    acc = 103.1668 * math.exp(-0.004354 * cpl) - 3.1669
    return max(0.0, min(100.0, acc))


def run_analyze() -> int:
    app_js = APP_JS_PATH.read_text(encoding="utf-8")
    sample_pgn = extract_sample_pgn(app_js)
    cfg = server.load_config()
    balanced_ms = 400
    for b in cfg.get("budgets", []):
        if str(b.get("id", "")).lower() == "balanced":
            balanced_ms = int(b["movetimeMs"])
            break

    engine_path, engine_source = server.discover_engine(
        cli_engine=None,
        env_engine=os.environ.get("CHESS_ENGINE_PATH", "").strip() or None,
        config_engine=str(cfg.get("enginePath", "")).strip() or None,
        app_dir=ROOT,
    )
    if not engine_path:
        print(server.friendly_no_engine_message(), file=sys.stderr)
        return 1

    game = chess_core.parse_pgn(sample_pgn)
    evals: list[dict[str, Any]] = []
    classifications: dict[str, dict[str, Any]] = {}

    with uci_client.UCIClient(engine_path, timeout=10.0) as client:
        client.uci(timeout=5.0)
        client.configure_for_analysis(hash_mb=int(cfg.get("hashMb", 32)))
        client.ucinewgame()
        engine_name = client.id_name

        prev_entry: dict[str, Any] | None = None
        for ply, fen in enumerate(game.positions):
            entry = server.analyze_position_result(
                client=client,
                ply=ply,
                fen=fen,
                movetime_ms=balanced_ms,
                cancel_check=lambda: False,
            )
            assert entry is not None
            if ply >= 1 and prev_entry is not None:
                mv = game.moves[ply - 1]
                entry["explanation"] = explainer.explain_move(
                    fen_before=game.positions[ply - 1],
                    played_uci=mv.uci,
                    fen_after=fen,
                    prev_ev=prev_entry,
                    curr_ev=entry,
                )
                cls = explainer.classify_move_py(
                    mv.uci, mv.color, mv.is_checkmate, prev_entry, entry
                )
                if cls is not None:
                    classifications[str(ply)] = cls
            evals.append(entry)
            prev_entry = entry

    sums = {"w": 0.0, "b": 0.0}
    counts = {"w": 0, "b": 0}
    for mv in game.moves:
        cls = classifications.get(str(mv.ply))
        if cls:
            sums[mv.color] += move_accuracy_from_cpl(cls["cpLoss"], bool(cls["matchedBest"]))
            counts[mv.color] += 1

    accuracy = {
        "w": round(sums["w"] / counts["w"], 1) if counts["w"] else None,
        "b": round(sums["b"] / counts["b"], 1) if counts["b"] else None,
    }
    critical_plies = [
        mv.ply
        for mv in game.moves
        if classifications.get(str(mv.ply), {}).get("key") in ("mistake", "blunder")
    ]

    snapshot = {
        "budget": "Balanced",
        "movetimeMs": balanced_ms,
        "engineName": engine_name,
        "engineSource": engine_source,
        "game": game.to_dict(),
        "evals": evals,
        "classifications": classifications,
        "accuracy": accuracy,
        "criticalPlies": critical_plies,
    }
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    DATA_PATH.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {DATA_PATH} ({len(game.moves)} plies, {len(critical_plies)} critical, engine={engine_name})")
    return 0


def _sq_xy(sq: str, board_x: float, board_y: float, sq_size: float) -> tuple[float, float]:
    f = chess_core.FILES.index(sq[0])
    r = int(sq[1]) - 1
    return board_x + f * sq_size, board_y + (7 - r) * sq_size


def _escape(text: str) -> str:
    return html.escape(text, quote=True)


def _wrap_text(text: str, max_chars: int = 52) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= max_chars:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines[:2]


def _pick_critical_ply(snapshot: dict[str, Any]) -> int:
    crits: list[int] = snapshot.get("criticalPlies", [])
    classifications = snapshot["classifications"]
    if not crits:
        return len(snapshot["game"]["moves"])
    # Prefer the first blunder with a bestMoveUci & explanation, else worst mistake
    best_ply = crits[0]
    best_score = -1
    for ply in crits:
        cls = classifications.get(str(ply), {})
        ev_prev = snapshot["evals"][ply - 1]
        score = (10000 if cls.get("key") == "blunder" else 0) + min(9000, int(cls.get("cpLoss", 0)))
        if ev_prev.get("bestMoveUci") and score > best_score:
            best_score = score
            best_ply = ply
    return best_ply


def _count_classes(snapshot: dict[str, Any]) -> dict[str, dict[str, int]]:
    keys = ("best", "good", "inaccuracy", "mistake", "blunder")
    counts = {"w": {k: 0 for k in keys}, "b": {k: 0 for k in keys}}
    for mv in snapshot["game"]["moves"]:
        cls = snapshot["classifications"].get(str(mv["ply"]))
        if cls and cls["key"] in counts[mv["color"]]:
            counts[mv["color"]][cls["key"]] += 1
    return counts


def _format_loss_text(cls: dict[str, Any], prev_ev: dict[str, Any], curr_ev: dict[str, Any], color: str) -> str:
    b_mate = explainer.mover_mate(prev_ev, color)
    a_mate = explainer.mover_mate(curr_ev, color)
    if b_mate is not None and b_mate > 0 and not (a_mate is not None and a_mate > 0):
        return f"Missed mate in {max(1, round(b_mate))}"
    if not (b_mate is not None and b_mate < 0) and (a_mate is not None and a_mate < 0):
        return f"Allowed mate in {max(1, round(abs(a_mate)))}"
    cpl = int(cls.get("cpLoss", 0))
    if 0 < cpl < PSEUDO_MATE_GUARD:
        return f"−{cpl / 100:.1f}"
    return ""


def generate_svg() -> int:
    if not DATA_PATH.is_file():
        print(f"Error: {DATA_PATH} not found. Run with --analyze first.", file=sys.stderr)
        return 1

    snapshot = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    styles_text = STYLES_PATH.read_text(encoding="utf-8")
    app_js = APP_JS_PATH.read_text(encoding="utf-8")
    cv = parse_css_vars(styles_text)
    class_meta = extract_class_meta(app_js)
    piece_defs = extract_piece_defs(app_js)

    # Colors taken straight from styles.css variables
    c_bg = cv["bg"]
    c_surface = cv["surface"]
    c_subtle = cv["surface-subtle"]
    c_border = cv["border"]
    c_border_sub = cv["border-subtle"]
    c_text = cv["text"]
    c_muted = cv["muted"]
    c_accent = cv["accent"]
    c_sq_light = cv["sq-light"]
    c_sq_dark = cv["sq-dark"]
    c_eval_w = cv["eval-white"]
    c_eval_b = cv["eval-black"]
    c_graph_bg = cv["graph-bg"]
    c_graph_line = cv["graph-line"]
    c_graph_zero = cv["graph-zero"]
    c_arrow_err = cv["arrow-error"]
    c_cls = {
        "best": cv["cls-best"],
        "good": cv["cls-good"],
        "inaccuracy": cv["cls-inaccuracy"],
        "mistake": cv["cls-mistake"],
        "blunder": cv["cls-blunder"],
    }

    game = snapshot["game"]
    headers = game["headers"]
    moves: list[dict[str, Any]] = game["moves"]
    positions: list[str] = game["positions"]
    evals: list[dict[str, Any]] = snapshot["evals"]
    classifications: dict[str, dict[str, Any]] = snapshot["classifications"]
    accuracy = snapshot["accuracy"]
    total_plies = len(moves)
    counts = _count_classes(snapshot)
    crit_ply = _pick_critical_ply(snapshot)
    crit_move = moves[crit_ply - 1]
    crit_cls = classifications[str(crit_ply)]
    crit_prev_ev = evals[crit_ply - 1]
    crit_curr_ev = evals[crit_ply]
    crit_exp = crit_curr_ev.get("explanation") or {}

    # Layout constants (960 x 540 dark-theme mirror of real app)
    W, H = 960, 540
    board_x, board_y, board_size = 56, 86, 384
    sq = board_size / 8.0
    eval_x, eval_w = 24, 22
    panel_x, panel_w = 466, 470

    # Timeline percentages (28s total loop)
    # 0-12%: Import & Start Review progress
    # 12-60%: Ply-by-ply playback
    # 60-74%: Critical moment focus (badge pop, arrow below pieces, coach explanation)
    # 74-84%: Try best move success banner
    # 84-100%: Final summary hold (also static reduced-motion frame!)
    p_play_start = 12.0
    p_play_end = 60.0
    p_crit_start = 60.0
    p_crit_end = 74.0
    p_retry_start = 74.0
    p_retry_end = 84.0
    p_final_start = 84.0
    ply_span = (p_play_end - p_play_start) / max(1, total_plies)

    css_lines: list[str] = [
        f"svg {{ font-family: system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif; background: {c_bg}; }}",
        ".mono { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }",
        ".frame { opacity: 0; }",
        "@keyframes fade-hold {",
        "  0%, 100% { opacity: 0; }",
        "}",
    ]

    # Import panel fades out right after 12%
    css_lines.append(
        "@keyframes import-card { 0%, 10% { opacity: 1; } 12%, 100% { opacity: 0; } }"
        " .import-overlay { animation: import-card 28s linear infinite; }"
    )
    css_lines.append(
        "@keyframes import-fill { 0% { width: 0px; } 10% { width: 438px; } 100% { width: 438px; } }"
        " .import-progress { animation: import-fill 28s linear infinite; }"
    )
    css_lines.append(
        "@keyframes collapsed-bar { 0%, 10.5% { opacity: 0; } 12%, 100% { opacity: 1; } }"
        " .collapsed-bar { opacity: 0; animation: collapsed-bar 28s linear infinite; }"
    )

    # Generate step keyframes for each ply frame during playback
    for ply in range(total_plies + 1):
        t0 = 0.0 if ply == 0 else p_play_start + (ply - 1) * ply_span
        t1 = p_play_start if ply == 0 else p_play_start + ply * ply_span
        # Keep frame hidden at start of loop, show during its slice
        a0 = max(0.0, t0 - 0.05)
        a1 = min(100.0, t1 - 0.05)
        if ply == 0:
            kf = f"@keyframes ply-{ply} {{ 0%, {a1:.2f}% {{ opacity: 1; }} {t1:.2f}%, 100% {{ opacity: 0; }} }}"
        elif ply == total_plies:
            # Final ply also shows during 84%-100% final summary hold
            kf = (
                f"@keyframes ply-{ply} {{ 0%, {a0:.2f}% {{ opacity: 0; }} "
                f"{t0:.2f}%, {t1:.2f}% {{ opacity: 1; }} "
                f"{t1 + 0.05:.2f}%, {p_final_start - 0.05:.2f}% {{ opacity: 0; }} "
                f"{p_final_start:.2f}%, 100% {{ opacity: 1; }} }}"
            )
        else:
            kf = (
                f"@keyframes ply-{ply} {{ 0%, {a0:.2f}% {{ opacity: 0; }} "
                f"{t0:.2f}%, {a1:.2f}% {{ opacity: 1; }} "
                f"{t1:.2f}%, 100% {{ opacity: 0; }} }}"
            )
        css_lines.append(kf)
        css_lines.append(f".ply-{ply} {{ animation: ply-{ply} {TOTAL_DURATION_S}s step-end infinite; }}")

    # Critical moment overlay (badge pop, arrow below pieces, coach explanation)
    css_lines.append(
        f"@keyframes crit-moment {{ 0%, {p_crit_start - 0.1:.2f}% {{ opacity: 0; }} "
        f"{p_crit_start:.2f}%, {p_retry_end - 0.1:.2f}% {{ opacity: 1; }} "
        f"{p_retry_end:.2f}%, 100% {{ opacity: 0; }} }}"
        f" .crit-moment {{ opacity: 0; animation: crit-moment {TOTAL_DURATION_S}s step-end infinite; }}"
    )
    css_lines.append(
        f"@keyframes badge-pop {{ 0%, {p_crit_start:.2f}% {{ transform: scale(0.3); opacity: 0; }} "
        f"{p_crit_start + 1.5:.2f}% {{ transform: scale(1.12); opacity: 1; }} "
        f"{p_crit_start + 2.6:.2f}%, {p_retry_end:.2f}% {{ transform: scale(1); opacity: 1; }} "
        f"{p_retry_end + 0.1:.2f}%, 100% {{ opacity: 0; }} }}"
        f" .crit-badge {{ transform-box: fill-box; transform-origin: center; animation: badge-pop {TOTAL_DURATION_S}s ease-out infinite; }}"
    )
    # Retry success banner
    css_lines.append(
        f"@keyframes retry-win {{ 0%, {p_retry_start - 0.1:.2f}% {{ opacity: 0; }} "
        f"{p_retry_start:.2f}%, {p_retry_end - 0.1:.2f}% {{ opacity: 1; }} "
        f"{p_retry_end:.2f}%, 100% {{ opacity: 0; }} }}"
        f" .retry-win {{ opacity: 0; animation: retry-win {TOTAL_DURATION_S}s step-end infinite; }}"
    )
    # Eval graph progressive reveal mask
    css_lines.append(
        f"@keyframes graph-reveal {{ 0%, {p_play_start:.2f}% {{ width: 0px; }} "
        f"{p_play_end:.2f}%, 100% {{ width: 446px; }} }}"
        f" .graph-reveal {{ animation: graph-reveal {TOTAL_DURATION_S}s linear infinite; }}"
    )
    # Summary final highlight
    css_lines.append(
        f"@keyframes final-show {{ 0%, {p_final_start - 0.1:.2f}% {{ opacity: 0; }} "
        f"{p_final_start:.2f}%, 100% {{ opacity: 1; }} }}"
        f" .final-only {{ opacity: 0; animation: final-show {TOTAL_DURATION_S}s step-end infinite; }}"
    )
    # Move rows appear progressively
    for idx in range(0, total_plies, 2):
        row_t = p_play_start + idx * ply_span
        css_lines.append(
            f"@keyframes mrow-{idx} {{ 0%, {max(0.0, row_t - 0.1):.2f}% {{ opacity: 0.18; }} "
            f"{row_t:.2f}%, 100% {{ opacity: 1; }} }}"
            f" .mrow-{idx} {{ animation: mrow-{idx} {TOTAL_DURATION_S}s step-end infinite; }}"
        )

    # Reduced motion: freeze on a single crisp final summary frame
    css_lines.extend([
        "@media (prefers-reduced-motion: reduce) {",
        "  * { animation: none !important; }",
        "  .import-overlay, .crit-moment, .retry-win { opacity: 0 !important; }",
        "  .collapsed-bar, .final-only, .mrow-all { opacity: 1 !important; }",
        f"  .ply-{total_plies} {{ opacity: 1 !important; }}",
        "  .graph-reveal { width: 446px !important; }",
        "}",
    ])

    # Build <defs>
    defs_parts: list[str] = [
        '<clipPath id="graph-clip"><rect class="graph-reveal" x="0" y="0" width="446" height="62"/></clipPath>',
        f'<marker id="demo-arrow-head" markerWidth="4.2" markerHeight="4.2" refX="2.7" refY="2.1" orient="auto">'
        f'<polygon points="0 0, 4.2 2.1, 0 4.2" fill="{c_arrow_err}"/></marker>',
    ]
    for ch, body in piece_defs.items():
        defs_parts.append(f'<symbol id="pc-{ch}" viewBox="0 0 45 45">{body}</symbol>')

    # Helper to render a board state from FEN using chess_core.Position
    def render_pieces_for_fen(fen: str, extra_cls: str = "") -> str:
        pos = chess_core.Position.from_fen(fen)
        items: list[str] = []
        for rank in range(8):
            for file in range(8):
                p = pos.board[(rank << 3) | file]
                if p is None:
                    continue
                px = board_x + file * sq + 3
                py = board_y + (7 - rank) * sq + 3
                items.append(
                    f'<use href="#pc-{p}" x="{px:.1f}" y="{py:.1f}" width="{sq - 6:.1f}" height="{sq - 6:.1f}"/>'
                )
        return f'<g class="{extra_cls}">' + "".join(items) + "</g>"

    # Board static checkerboard
    squares_svg: list[str] = []
    for vr in range(8):
        rank = 7 - vr
        for vc in range(8):
            is_light = (rank + vc) % 2 == 1
            sx = board_x + vc * sq
            sy = board_y + vr * sq
            squares_svg.append(
                f'<rect x="{sx:.1f}" y="{sy:.1f}" width="{sq:.1f}" height="{sq:.1f}" '
                f'fill="{c_sq_light if is_light else c_sq_dark}"/>'
            )
            if vc == 0:
                squares_svg.append(
                    f'<text x="{sx + 3:.1f}" y="{sy + 11:.1f}" font-size="9" font-weight="700" '
                    f'fill="{"#2b421c" if is_light else "#f2f5e6"}">{rank + 1}</text>'
                )
            if vr == 7:
                squares_svg.append(
                    f'<text x="{sx + sq - 9:.1f}" y="{sy + sq - 3:.1f}" font-size="9" font-weight="700" '
                    f'fill="{"#2b421c" if is_light else "#f2f5e6"}">{chess_core.FILES[vc]}</text>'
                )

    # Ply frames (last move highlight + pieces + eval bar)
    ply_frames_svg: list[str] = []
    for ply in range(total_plies + 1):
        ev = evals[ply]
        pct = eval_to_graph_pct(ev)
        ev_txt = format_eval_display(ev)
        fill_h = (pct / 100.0) * board_size
        fill_y = board_y + (board_size - fill_h)
        on_white = pct >= 50.0
        txt_y = board_y + board_size - 8 if on_white else board_y + 15
        txt_fill = "#0f172a" if on_white else "#f8fafc"
        hl = ""
        badge_el = ""
        if ply >= 1:
            mv = moves[ply - 1]
            u = mv["uci"]
            fx, fy = _sq_xy(u[0:2], board_x, board_y, sq)
            tx, ty = _sq_xy(u[2:4], board_x, board_y, sq)
            hl = (
                f'<rect x="{fx:.1f}" y="{fy:.1f}" width="{sq:.1f}" height="{sq:.1f}" fill="#f6f655" fill-opacity="0.48"/>'
                f'<rect x="{tx:.1f}" y="{ty:.1f}" width="{sq:.1f}" height="{sq:.1f}" fill="#f6f655" fill-opacity="0.54"/>'
            )
            cls = classifications.get(str(ply))
            if cls:
                ckey = cls["key"]
                sym = class_meta[ckey]["symbol"]
                badge_el = (
                    f'<circle cx="{tx + sq - 10:.1f}" cy="{ty + 10:.1f}" r="9.5" fill="{c_cls[ckey]}" stroke="#ffffff" stroke-width="1.5"/>'
                    f'<text x="{tx + sq - 10:.1f}" y="{ty + 13.5:.1f}" text-anchor="middle" font-size="9" font-weight="800" fill="#ffffff">{_escape(sym)}</text>'
                )
        # Eval graph cursor
        cx = panel_x + 12 + (ply / max(1, total_plies)) * 446
        ply_frames_svg.append(
            f'<g class="frame ply-{ply}">'
            f'{hl}'
            f'{render_pieces_for_fen(positions[ply])}'
            f'{badge_el}'
            f'<rect x="{eval_x}" y="{board_y}" width="{eval_w}" height="{board_size}" rx="5" fill="{c_eval_b}" stroke="{c_border}"/>'
            f'<rect x="{eval_x}" y="{fill_y:.1f}" width="{eval_w}" height="{fill_h:.1f}" rx="4" fill="{c_eval_w}"/>'
            f'<text x="{eval_x + eval_w / 2:.1f}" y="{txt_y:.1f}" text-anchor="middle" class="mono" font-size="8" font-weight="800" fill="{txt_fill}">{_escape(ev_txt)}</text>'
            f'<line x1="{cx:.1f}" y1="138" x2="{cx:.1f}" y2="200" stroke="{c_accent}" stroke-width="1.8"/>'
            f'</g>'
        )

    # Critical moment spotlight frame (blunder + best-move arrow BELOW pieces + coach text)
    cm_u = crit_move["uci"]
    cm_fx, cm_fy = _sq_xy(cm_u[0:2], board_x, board_y, sq)
    cm_tx, cm_ty = _sq_xy(cm_u[2:4], board_x, board_y, sq)
    best_u = crit_prev_ev.get("bestMoveUci") or ""
    arrow_svg = ""
    if len(best_u) >= 4:
        bx, by = _sq_xy(best_u[0:2], board_x, board_y, sq)
        ex, ey = _sq_xy(best_u[2:4], board_x, board_y, sq)
        arrow_svg = (
            f'<line x1="{bx + sq / 2:.1f}" y1="{by + sq / 2:.1f}" '
            f'x2="{ex + sq / 2:.1f}" y2="{ey + sq / 2:.1f}" '
            f'stroke="{c_arrow_err}" stroke-width="9" stroke-linecap="round" marker-end="url(#demo-arrow-head)"/>'
        )
    cm_ckey = crit_cls["key"]
    cm_sym = class_meta[cm_ckey]["symbol"]
    cm_loss = _format_loss_text(crit_cls, crit_prev_ev, crit_curr_ev, crit_move["color"])
    cm_headline = crit_exp.get("headline") or f"Played {crit_move['san']}."
    cm_better = crit_exp.get("bestReason") or ""
    cm_wrapped = _wrap_text(f"{cm_headline} {('Better: ' + cm_better) if cm_better else ''}".strip(), max_chars=58)

    crit_pct = eval_to_graph_pct(crit_curr_ev)
    crit_fill_h = (crit_pct / 100.0) * board_size
    crit_fill_y = board_y + (board_size - crit_fill_h)
    crit_on_white = crit_pct >= 50.0

    critical_svg = (
        f'<g class="crit-moment">'
        f'<rect x="{cm_fx:.1f}" y="{cm_fy:.1f}" width="{sq:.1f}" height="{sq:.1f}" fill="#f6f655" fill-opacity="0.50"/>'
        f'<rect x="{cm_tx:.1f}" y="{cm_ty:.1f}" width="{sq:.1f}" height="{sq:.1f}" fill="#f6f655" fill-opacity="0.56"/>'
        f'{arrow_svg}'
        f'{render_pieces_for_fen(positions[crit_ply])}'
        f'<g class="crit-badge">'
        f'<circle cx="{cm_tx + sq - 10:.1f}" cy="{cm_ty + 10:.1f}" r="11" fill="{c_cls[cm_ckey]}" stroke="#ffffff" stroke-width="2"/>'
        f'<text x="{cm_tx + sq - 10:.1f}" y="{cm_ty + 14:.1f}" text-anchor="middle" font-size="10" font-weight="800" fill="#ffffff">{_escape(cm_sym)}</text>'
        f'</g>'
        f'<rect x="{eval_x}" y="{board_y}" width="{eval_w}" height="{board_size}" rx="5" fill="{c_eval_b}" stroke="{c_border}"/>'
        f'<rect x="{eval_x}" y="{crit_fill_y:.1f}" width="{eval_w}" height="{crit_fill_h:.1f}" rx="4" fill="{c_eval_w}"/>'
        f'<text x="{eval_x + eval_w / 2:.1f}" y="{board_y + board_size - 8 if crit_on_white else board_y + 15:.1f}" text-anchor="middle" class="mono" font-size="8" font-weight="800" fill="{"#0f172a" if crit_on_white else "#f8fafc"}">{_escape(format_eval_display(crit_curr_ev))}</text>'
        f'<rect x="{panel_x}" y="446" width="{panel_w}" height="74" rx="8" fill="{c_subtle}" stroke="{c_cls[cm_ckey]}" stroke-width="1.4"/>'
        f'<rect x="{panel_x + 12}" y="456" width="66" height="17" rx="8.5" fill="{c_cls[cm_ckey]}" fill-opacity="0.22"/>'
        f'<text x="{panel_x + 45}" y="468" text-anchor="middle" font-size="9.5" font-weight="700" fill="{c_cls[cm_ckey]}">{_escape(cm_sym)} {class_meta[cm_ckey]["label"]}</text>'
        f'<text x="{panel_x + 86}" y="468" font-size="10.5" font-weight="700" fill="{c_text}">Played {_escape(crit_move["san"])}{(" (" + _escape(cm_loss) + ")") if cm_loss else ""} · Best: {_escape(crit_prev_ev.get("bestMoveSan") or "")}</text>'
        + "".join(
            f'<text x="{panel_x + 12}" y="{488 + i * 14}" font-size="10" fill="{c_muted if i else c_text}">{_escape(line)}</text>'
            for i, line in enumerate(cm_wrapped)
        )
        + "</g>"
    )

    # Retry success banner during 74%-84%
    retry_svg = (
        f'<g class="retry-win">'
        f'<rect x="{board_x + 82}" y="{board_y + board_size - 38}" width="220" height="28" rx="14" fill="#16a34a" stroke="#bbf7d0" stroke-width="1.5"/>'
        f'<text x="{board_x + 192}" y="{board_y + board_size - 20}" text-anchor="middle" font-size="11.5" font-weight="700" fill="#ffffff">Correct! {_escape(crit_prev_ev.get("bestMoveSan") or "")} is best</text>'
        f'</g>'
    )

    # Eval graph polyline & critical dots (data from JSON)
    gx, gy, gw, gh = panel_x + 12, 138, 446, 62
    g_pts: list[tuple[float, float]] = []
    crit_dots: list[str] = []
    for ply in range(total_plies + 1):
        pct = eval_to_graph_pct(evals[ply])
        px = gx + (ply / max(1, total_plies)) * gw
        py = gy + gh - (pct / 100.0) * gh
        g_pts.append((px, py))
        cls = classifications.get(str(ply))
        if cls and cls["key"] in ("mistake", "blunder"):
            crit_dots.append(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{"3.5" if cls["key"] == "blunder" else "2.7"}" '
                f'fill="{c_cls[cls["key"]]}" stroke="{c_surface}" stroke-width="1"/>'
            )
    mid_y = gy + gh / 2.0
    area_pts = f"{g_pts[0][0]:.1f},{mid_y:.1f} " + " ".join(f"{x:.1f},{y:.1f}" for x, y in g_pts) + f" {g_pts[-1][0]:.1f},{mid_y:.1f}"
    line_pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in g_pts)

    # Summary stacked bars (counts printed on segments)
    def build_bar(side: str, y_pos: float) -> str:
        total = sum(counts[side].values())
        if total == 0:
            return ""
        cur_x = panel_x + 34
        bar_w = 420.0
        segs: list[str] = []
        for k in ("best", "good", "inaccuracy", "mistake", "blunder"):
            cnt = counts[side][k]
            if cnt == 0:
                continue
            sw = (cnt / total) * bar_w
            segs.append(f'<rect x="{cur_x:.1f}" y="{y_pos:.1f}" width="{sw:.1f}" height="13" fill="{c_cls[k]}"/>')
            if sw >= 18:
                segs.append(
                    f'<text x="{cur_x + sw / 2:.1f}" y="{y_pos + 10:.1f}" text-anchor="middle" class="mono" font-size="8.5" font-weight="800" fill="#ffffff">{cnt}</text>'
                )
            cur_x += sw
        return "".join(segs)

    # Move list grid (all plies from JSON)
    move_rows_svg: list[str] = []
    cols = 2  # 2 move-pair columns to fit cleanly without scrolling
    for pair_idx in range(0, total_plies, 2):
        col = pair_idx // 2 % cols
        row = (pair_idx // 2) // cols
        if row >= 7:
            break
        rx = panel_x + 12 + col * 224
        ry = 345 + row * 14.5
        mv_w = moves[pair_idx]
        cls_w = classifications.get(str(mv_w["ply"]))
        w_sym = class_meta[cls_w["key"]]["symbol"] if cls_w else ""
        w_col = c_cls[cls_w["key"]] if cls_w else c_muted
        b_frag = ""
        if pair_idx + 1 < total_plies:
            mv_b = moves[pair_idx + 1]
            cls_b = classifications.get(str(mv_b["ply"]))
            b_sym = class_meta[cls_b["key"]]["symbol"] if cls_b else ""
            b_col = c_cls[cls_b["key"]] if cls_b else c_muted
            b_frag = (
                f'<text x="{rx + 122}" y="{ry:.1f}" class="mono" font-size="9.5" fill="{c_text}">{_escape(mv_b["san"])}</text>'
                + (
                    f'<circle cx="{rx + 190}" cy="{ry - 3.2:.1f}" r="6" fill="{b_col}"/>'
                    f'<text x="{rx + 190}" y="{ry - 0.5:.1f}" text-anchor="middle" font-size="6.8" font-weight="800" fill="#ffffff">{_escape(b_sym)}</text>'
                    if cls_b else ""
                )
            )
        move_rows_svg.append(
            f'<g class="mrow-{pair_idx} mrow-all">'
            f'<text x="{rx}" y="{ry:.1f}" class="mono" font-size="9" fill="{c_muted}">{mv_w["moveNumber"]}.</text>'
            f'<text x="{rx + 26}" y="{ry:.1f}" class="mono" font-size="9.5" fill="{c_text}">{_escape(mv_w["san"])}</text>'
            + (
                f'<circle cx="{rx + 94}" cy="{ry - 3.2:.1f}" r="6" fill="{w_col}"/>'
                f'<text x="{rx + 94}" y="{ry - 0.5:.1f}" text-anchor="middle" font-size="6.8" font-weight="800" fill="#ffffff">{_escape(w_sym)}</text>'
                if cls_w else ""
            )
            + b_frag
            + "</g>"
        )

    final_ev_txt = format_eval_display(evals[-1])
    w_acc_txt = f"{accuracy['w']:.1f}%" if accuracy["w"] is not None else "—"
    b_acc_txt = f"{accuracy['b']:.1f}%" if accuracy["b"] is not None else "—"

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Animated ChessReview demo of sample game">
  <defs>{"".join(defs_parts)}</defs>
  <style>{"".join(css_lines)}</style>

  <!-- App Background & Topbar -->
  <rect width="{W}" height="{H}" fill="{c_bg}"/>
  <rect x="0" y="0" width="{W}" height="46" fill="{c_surface}"/>
  <line x1="0" y1="46" x2="{W}" y2="46" stroke="{c_border_sub}"/>
  <text x="24" y="29" font-size="16" font-weight="800" fill="{c_text}">Chess<tspan fill="{c_accent}">Review</tspan></text>
  <rect x="134" y="13" width="104" height="20" rx="10" fill="{c_subtle}" stroke="{c_border_sub}"/>
  <circle cx="146" cy="23" r="3.5" fill="{cv['status-ok']}"/>
  <text x="156" y="27" font-size="10.5" font-weight="600" fill="{c_text}">{_escape(snapshot['engineName'])}</text>
  <g font-size="10" font-weight="600" fill="{c_muted}">
    <rect x="752" y="12" width="60" height="22" rx="6" fill="{c_subtle}" stroke="{c_border}"/>
    <text x="782" y="27" text-anchor="middle">Green</text>
    <rect x="820" y="12" width="54" height="22" rx="6" fill="{c_subtle}" stroke="{c_border}"/>
    <text x="847" y="27" text-anchor="middle">Badge</text>
    <rect x="882" y="12" width="54" height="22" rx="6" fill="{c_subtle}" stroke="{c_border}"/>
    <text x="909" y="27" text-anchor="middle">Arrow</text>
  </g>

  <!-- Player Bars -->
  <rect x="{board_x}" y="60" width="10" height="10" rx="2" fill="#141921" stroke="#64748b"/>
  <text x="{board_x + 17}" y="69" font-size="12" font-weight="700" fill="{c_text}">{_escape(headers.get('Black', 'Black'))} <tspan fill="{c_muted}" font-weight="500">({_escape(headers.get('BlackElo', ''))})</tspan></text>
  <rect x="{board_x}" y="484" width="10" height="10" rx="2" fill="#f8fafc" stroke="#94a3b8"/>
  <text x="{board_x + 17}" y="493" font-size="12" font-weight="700" fill="{c_text}">{_escape(headers.get('White', 'White'))} <tspan fill="{c_muted}" font-weight="500">({_escape(headers.get('WhiteElo', ''))})</tspan></text>

  <!-- Board Static Base -->
  <rect x="{board_x - 2}" y="{board_y - 2}" width="{board_size + 4}" height="{board_size + 4}" rx="6" fill="{c_border}"/>
  {"".join(squares_svg)}

  <!-- Animated Ply Frames -->
  {"".join(ply_frames_svg)}
  {critical_svg}
  {retry_svg}

  <!-- Playback bar under board -->
  <text x="{board_x + board_size / 2:.1f}" y="520" text-anchor="middle" class="mono" font-size="10" fill="{c_muted}">|&#9664;  &#9664;  &#9654; Play  &#9654;  &#9654;|  &#9650;! &#9660;!  ·  {total_plies} plies</text>

  <!-- Right Panel: Collapsed Header (post-import) -->
  <g class="collapsed-bar">
    <rect x="{panel_x}" y="60" width="{panel_w}" height="42" rx="8" fill="{c_surface}" stroke="{c_border_sub}"/>
    <text x="{panel_x + 14}" y="85" font-size="11.5" font-weight="700" fill="{c_text}">{_escape(headers.get('White', 'White'))} vs {_escape(headers.get('Black', 'Black'))}</text>
    <rect x="{panel_x + 216}" y="72" width="38" height="18" rx="9" fill="{c_subtle}" stroke="{c_border}"/>
    <text x="{panel_x + 235}" y="84" text-anchor="middle" class="mono" font-size="9.5" font-weight="700" fill="{c_text}">{_escape(game['result'])}</text>
    <rect x="{panel_x + 372}" y="69" width="84" height="24" rx="6" fill="{c_accent}"/>
    <text x="{panel_x + 414}" y="85" text-anchor="middle" font-size="10.5" font-weight="700" fill="{cv['accent-text']}">New review</text>
  </g>

  <!-- Right Panel: Import Overlay (0%-12%) -->
  <g class="import-overlay">
    <rect x="{panel_x}" y="60" width="{panel_w}" height="42" rx="8" fill="{c_surface}" stroke="{c_accent}" stroke-width="1.2"/>
    <text x="{panel_x + 16}" y="77" font-size="10" font-weight="700" fill="{c_accent}">Analyzing PGN · {snapshot['budget']} ({snapshot['movetimeMs']}ms)…</text>
    <rect x="{panel_x + 16}" y="85" width="438" height="6" rx="3" fill="{cv['surface-hover']}"/>
    <rect class="import-progress" x="{panel_x + 16}" y="85" width="0" height="6" rx="3" fill="{c_accent}"/>
  </g>

  <!-- Eval Graph Card -->
  <rect x="{panel_x}" y="112" width="{panel_w}" height="96" rx="8" fill="{c_surface}" stroke="{c_border_sub}"/>
  <text x="{panel_x + 12}" y="129" font-size="9.5" font-weight="700" fill="{c_muted}">EVAL GRAPH</text>
  <text x="{panel_x + panel_w - 12}" y="129" text-anchor="end" class="mono" font-size="9.5" fill="{c_muted}">Final: {_escape(final_ev_txt)}</text>
  <rect x="{gx}" y="{gy}" width="{gw}" height="{gh}" rx="5" fill="{c_graph_bg}" stroke="{c_border}"/>
  <line x1="{gx}" y1="{mid_y:.1f}" x2="{gx + gw}" y2="{mid_y:.1f}" stroke="{c_graph_zero}" stroke-width="1" stroke-dasharray="3 3"/>
  <g clip-path="url(#graph-clip)">
    <polygon points="{area_pts}" fill="{cv['graph-fill-pos']}"/>
    <polyline points="{line_pts}" fill="none" stroke="{c_graph_line}" stroke-width="1.7" stroke-linejoin="round"/>
    {"".join(crit_dots)}
  </g>

  <!-- Summary Card -->
  <rect x="{panel_x}" y="218" width="{panel_w}" height="82" rx="8" fill="{c_surface}" stroke="{c_border_sub}"/>
  <text x="{panel_x + 12}" y="235" font-size="9.5" font-weight="700" fill="{c_muted}">SUMMARY &amp; ACCURACY (EST.)</text>
  <text x="{panel_x + 12}" y="253" font-size="10.5" font-weight="600" fill="{c_text}">White: <tspan class="mono" font-weight="800" fill="{c_accent}">{w_acc_txt}</tspan></text>
  <text x="{panel_x + 150}" y="253" font-size="10.5" font-weight="600" fill="{c_text}">Black: <tspan class="mono" font-weight="800" fill="{c_accent}">{b_acc_txt}</tspan></text>
  <text x="{panel_x + 16}" y="274" class="mono" font-size="9.5" font-weight="700" fill="{c_muted}">W</text>
  <g>{build_bar('w', 264)}</g>
  <text x="{panel_x + 16}" y="292" class="mono" font-size="9.5" font-weight="700" fill="{c_muted}">B</text>
  <g>{build_bar('b', 282)}</g>

  <!-- Move List Card -->
  <rect x="{panel_x}" y="310" width="{panel_w}" height="128" rx="8" fill="{c_surface}" stroke="{c_border_sub}"/>
  <text x="{panel_x + 12}" y="326" font-size="9" font-weight="700" fill="{c_muted}">MOVES ({total_plies} PLIES)</text>
  <line x1="{panel_x + 12}" y1="331" x2="{panel_x + panel_w - 12}" y2="331" stroke="{c_border_sub}" stroke-width="1"/>
  {"".join(move_rows_svg)}

  <!-- Final Static Coach Summary -->
  <g class="final-only">
    <rect x="{panel_x}" y="446" width="{panel_w}" height="74" rx="8" fill="{c_surface}" stroke="{c_border_sub}"/>
    <text x="{panel_x + 14}" y="467" font-size="11" font-weight="700" fill="{c_text}">Review Complete · {_escape(game['result'])} · {_escape(final_ev_txt)}</text>
    <text x="{panel_x + 14}" y="486" font-size="10" fill="{c_muted}">Critical moments: {len(snapshot['criticalPlies'])} · W {w_acc_txt} / B {b_acc_txt} (est.)</text>
    <text x="{panel_x + 14}" y="504" font-size="9.5" fill="{c_accent}">127.0.0.1 local-only · Zero external requests · Any UCI engine</text>
  </g>
</svg>
'''

    SVG_PATH.parent.mkdir(parents=True, exist_ok=True)
    SVG_PATH.write_text(svg, encoding="utf-8")

    # Self-check: verify counts, plies, and accuracy figures match sample-review.json
    assert f"({total_plies} PLIES)" in svg or f"{total_plies} plies" in svg, "Ply count mismatch in SVG"
    assert w_acc_txt in svg, f"White accuracy {w_acc_txt} missing from SVG"
    assert b_acc_txt in svg, f"Black accuracy {b_acc_txt} missing from SVG"
    assert f"Critical moments: {len(snapshot['criticalPlies'])}" in svg, "Critical count mismatch"
    for side in ("w", "b"):
        for k, cnt in counts[side].items():
            if cnt > 0:
                assert f">{cnt}</text>" in svg, f"Missing count {cnt} for {side}/{k} in SVG"
    assert "<script" not in svg.lower(), "SVG must not contain <script>"
    assert "foreignobject" not in svg.lower(), "SVG must not contain foreignObject"
    size_kb = SVG_PATH.stat().st_size / 1024
    assert size_kb < 700, f"SVG too large: {size_kb:.1f} KB"

    print(f"Wrote {SVG_PATH} ({size_kb:.1f} KB) — self-check passed ({total_plies} plies, W {w_acc_txt}, B {b_acc_txt})")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ChessReview README animated SVG from real analysis data.")
    parser.add_argument(
        "--analyze",
        action="store_true",
        help="Run the local UCI engine on the built-in SAMPLE_PGN and write docs/data/sample-review.json.",
    )
    args = parser.parse_args()
    return run_analyze() if args.analyze else generate_svg()


if __name__ == "__main__":
    raise SystemExit(main())
