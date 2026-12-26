"""Deterministic, offline tactical & positional move explainer for ChessReview.

Uses chess_core.Position and engine PV lines (prev_eval, curr_eval) to produce
concise 1-2 sentence plain-English "Why?" explanations for each move.
"""

from __future__ import annotations

import math
from typing import Any

from chess_core import Move, Position, piece_color, sq_name

PIECE_VALUES: dict[str, int] = {
    "p": 1,
    "n": 3,
    "b": 3,
    "r": 5,
    "q": 9,
    "k": 0,
}

PIECE_NAMES: dict[str, str] = {
    "p": "pawn",
    "n": "knight",
    "b": "bishop",
    "r": "rook",
    "q": "queen",
    "k": "king",
}

CENTER_SQUARES = {"d4", "e4", "d5", "e5"}
EXTENDED_CENTER = {"c3", "c4", "c5", "c6", "d3", "d4", "d5", "d6", "e3", "e4", "e5", "e6", "f3", "f4", "f5", "f6"}
HOME_MINOR_SQ = {
    "w": (1, 2, 5, 6),       # b1, c1, f1, g1
    "b": (57, 58, 61, 62),   # b8, c8, f8, g8
}
MATE_SCALAR = 10000


def win_pct_from_cp(cp: float) -> float:
    """Lichess logistic win-probability curve from White's or mover's cp."""
    return 50.0 + 50.0 * (2.0 / (1.0 + math.exp(-0.00368208 * cp)) - 1.0)


def eval_to_scalar(ev: dict[str, Any] | None) -> float | None:
    if not ev:
        return None
    if ev.get("terminal") == "checkmate":
        return MATE_SCALAR if ev.get("winner") == "w" else -MATE_SCALAR
    mate_in = ev.get("mateIn")
    if mate_in is not None:
        if mate_in > 0:
            return MATE_SCALAR - mate_in
        if mate_in < 0:
            return -MATE_SCALAR - mate_in
        return MATE_SCALAR if ev.get("winner") == "w" else -MATE_SCALAR
    cp = ev.get("evalCp")
    if cp is not None:
        return float(cp)
    return None


def mover_mate(ev: dict[str, Any] | None, color: str) -> float | None:
    if not ev:
        return None
    if ev.get("terminal") == "checkmate":
        return 0.5 if ev.get("winner") == color else -0.5
    mate_in = ev.get("mateIn")
    if mate_in is not None and mate_in != 0:
        return mate_in if color == "w" else -mate_in
    return None


def classify_move_py(
    move_uci: str,
    mover_color: str,
    is_checkmate: bool,
    prev_ev: dict[str, Any] | None,
    curr_ev: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Classify a move using win-probability loss (mirrors frontend app.js)."""
    if not prev_ev or not curr_ev:
        return None
    if is_checkmate or (curr_ev.get("terminal") == "checkmate" and curr_ev.get("winner") == mover_color):
        return {"key": "best", "cpLoss": 0, "winLoss": 0.0, "matchedBest": True}
    if prev_ev.get("bestMoveUci") and move_uci == prev_ev["bestMoveUci"]:
        return {"key": "best", "cpLoss": 0, "winLoss": 0.0, "matchedBest": True}

    before_s = eval_to_scalar(prev_ev)
    after_s = eval_to_scalar(curr_ev)
    if before_s is None or after_s is None:
        return None

    sign = 1.0 if mover_color == "w" else -1.0
    b_mover = sign * before_s
    a_mover = sign * after_s
    b_mate = mover_mate(prev_ev, mover_color)
    a_mate = mover_mate(curr_ev, mover_color)

    had_win_mate = b_mate is not None and b_mate > 0
    has_win_mate = a_mate is not None and a_mate > 0
    was_getting_mated = b_mate is not None and b_mate < 0
    allows_mate = a_mate is not None and a_mate < 0

    cp_loss = max(0, round(b_mover - a_mover))

    if had_win_mate and not has_win_mate:
        return {"key": "blunder", "cpLoss": max(250, cp_loss), "winLoss": 50.0, "matchedBest": False}
    if not was_getting_mated and allows_mate:
        return {"key": "blunder", "cpLoss": max(250, cp_loss), "winLoss": 50.0, "matchedBest": False}
    if had_win_mate and has_win_mate:
        delay = max(0.0, a_mate - b_mate)
        if delay <= 1:
            return {"key": "best", "cpLoss": 0, "winLoss": 0.0, "matchedBest": False}
        if delay <= 3:
            return {"key": "good", "cpLoss": 20, "winLoss": 3.0, "matchedBest": False}
        return {"key": "inaccuracy", "cpLoss": 60, "winLoss": 7.0, "matchedBest": False}
    if was_getting_mated and allows_mate:
        loss = max(0.0, b_mover - a_mover)
        if loss <= 1:
            return {"key": "best", "cpLoss": 0, "winLoss": 0.0, "matchedBest": False}
        if loss <= 2:
            return {"key": "good", "cpLoss": 25, "winLoss": 3.5, "matchedBest": False}
        return {"key": "mistake", "cpLoss": 120, "winLoss": 12.0, "matchedBest": False}

    win_loss = max(0.0, win_pct_from_cp(b_mover) - win_pct_from_cp(a_mover))
    if b_mover >= 300 and a_mover <= -50:
        return {"key": "blunder", "cpLoss": max(250, cp_loss), "winLoss": round(win_loss, 1), "matchedBest": False}

    if win_loss <= 2.0:
        key = "best"
    elif win_loss <= 5.0:
        key = "good"
    elif win_loss <= 10.0:
        key = "inaccuracy"
    elif win_loss <= 20.0:
        key = "mistake"
    else:
        key = "blunder"
    return {"key": key, "cpLoss": cp_loss, "winLoss": round(win_loss, 1), "matchedBest": False}


def _piece_name(ch: str | None) -> str:
    if not ch:
        return "piece"
    return PIECE_NAMES.get(ch.lower(), "piece")


def _piece_val(ch: str | None) -> int:
    if not ch:
        return 0
    return PIECE_VALUES.get(ch.lower(), 0)


def _enemy(color: str) -> str:
    return "b" if color == "w" else "w"


def _material(pos: Position, color: str) -> int:
    total = 0
    for p in pos.board:
        if p is not None and piece_color(p) == color:
            total += _piece_val(p)
    return total


def _material_diff(pos: Position, color: str) -> int:
    return _material(pos, color) - _material(pos, _enemy(color))


def _find_move(pos: Position, uci: str | None) -> Move | None:
    if not uci or uci == "0000" or len(uci) < 4:
        return None
    low = uci.lower()
    for mv in pos.generate_legal_moves():
        if mv.uci == low:
            return mv
    return None


def _attacked_squares_by_piece(pos: Position, sq: int) -> set[int]:
    """Squares directly attacked/defended by the piece on `sq` (pseudo-legal)."""
    p = pos.board[sq]
    if p is None:
        return set()
    color = piece_color(p)
    ptype = p.lower()
    r, f = sq >> 3, sq & 7
    out: set[int] = set()

    if ptype == "p":
        dr = 1 if color == "w" else -1
        nr = r + dr
        if 0 <= nr < 8:
            for df in (-1, 1):
                nf = f + df
                if 0 <= nf < 8:
                    out.add((nr << 3) | nf)
    elif ptype == "n":
        for df, dr in ((1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)):
            nf, nr = f + df, r + dr
            if 0 <= nf < 8 and 0 <= nr < 8:
                out.add((nr << 3) | nf)
    elif ptype == "k":
        for df in (-1, 0, 1):
            for dr in (-1, 0, 1):
                if df == 0 and dr == 0:
                    continue
                nf, nr = f + df, r + dr
                if 0 <= nf < 8 and 0 <= nr < 8:
                    out.add((nr << 3) | nf)
    else:
        dirs: tuple[tuple[int, int], ...]
        if ptype == "b":
            dirs = ((1, 1), (1, -1), (-1, 1), (-1, -1))
        elif ptype == "r":
            dirs = ((1, 0), (-1, 0), (0, 1), (0, -1))
        else:
            dirs = ((1, 1), (1, -1), (-1, 1), (-1, -1), (1, 0), (-1, 0), (0, 1), (0, -1))
        for df, dr in dirs:
            nf, nr = f + df, r + dr
            while 0 <= nf < 8 and 0 <= nr < 8:
                to_sq = (nr << 3) | nf
                out.add(to_sq)
                if pos.board[to_sq] is not None:
                    break
                nf += df
                nr += dr
    return out


def _attackers_of(pos: Position, target_sq: int, by_color: str) -> list[tuple[int, str]]:
    res: list[tuple[int, str]] = []
    for sq, p in enumerate(pos.board):
        if p is not None and piece_color(p) == by_color:
            if target_sq in _attacked_squares_by_piece(pos, sq):
                res.append((sq, p))
    return res


def _is_defended(pos: Position, sq: int, owner: str) -> bool:
    return len(_attackers_of(pos, sq, owner)) > 0


def _captured_piece(pos: Position, mv: Move) -> tuple[str | None, int | None]:
    if mv.ep:
        cap_sq = ((mv.from_sq >> 3) << 3) | (mv.to_sq & 7)
        return pos.board[cap_sq], cap_sq
    p = pos.board[mv.to_sq]
    if p is not None:
        return p, mv.to_sq
    return None, None


def _simulate_pv(
    pos: Position,
    pv_uci: list[str],
    max_plies: int = 4,
) -> tuple[list[dict[str, Any]], Position]:
    """Walk up to `max_plies` of a PV line and record captures/SAN/UCI."""
    cur = pos
    steps: list[dict[str, Any]] = []
    for raw_uci in pv_uci[:max_plies]:
        mv = _find_move(cur, raw_uci)
        if mv is None:
            break
        mover = cur.turn
        moved_piece = cur.board[mv.from_sq]
        cap_piece, cap_sq = _captured_piece(cur, mv)
        cap_defended = _is_defended(cur, cap_sq, _enemy(mover)) if (cap_piece and cap_sq is not None) else False
        san = cur.move_to_san(mv)
        nxt = cur.apply_move(mv)
        steps.append(
            {
                "uci": mv.uci,
                "san": san,
                "mover": mover,
                "movedPiece": moved_piece,
                "fromSq": mv.from_sq,
                "toSq": mv.to_sq,
                "captured": cap_piece,
                "capturedSq": cap_sq,
                "capturedDefended": cap_defended,
                "promo": mv.promo,
                "castle": mv.castle,
                "givesCheck": nxt.in_check(nxt.turn),
                "isMate": nxt.in_check(nxt.turn) and not nxt.generate_legal_moves(),
                "posBefore": cur,
                "posAfter": nxt,
            }
        )
        cur = nxt
    return steps, cur


def _detect_fork(pos_after: Position, moved_to_sq: int, attacker_color: str) -> tuple[list[tuple[int, str]], bool]:
    """Check if the piece on `moved_to_sq` attacks 2+ valuable/undefended enemy pieces."""
    attacker = pos_after.board[moved_to_sq]
    if attacker is None or piece_color(attacker) != attacker_color:
        return [], False
    attacker_val = _piece_val(attacker)
    victim_color = _enemy(attacker_color)
    targets: list[tuple[int, str]] = []
    attacks_king = False

    for t_sq in _attacked_squares_by_piece(pos_after, moved_to_sq):
        tp = pos_after.board[t_sq]
        if tp is None or piece_color(tp) != victim_color:
            continue
        t_type = tp.lower()
        t_val = _piece_val(tp)
        if t_type == "k":
            attacks_king = True
            targets.append((t_sq, tp))
        elif t_val >= 3 or not _is_defended(pos_after, t_sq, victim_color):
            # Target is a minor+ piece or undefended pawn; ignore pawn attacking pawn unless undefended + fork
            if attacker.lower() == "k" and _is_defended(pos_after, t_sq, victim_color):
                continue
            if t_val > attacker_val or not _is_defended(pos_after, t_sq, victim_color):
                if t_type != "p" or not _is_defended(pos_after, t_sq, victim_color):
                    targets.append((t_sq, tp))

    # Sort highest value first (king always first)
    targets.sort(key=lambda item: (0 if item[1].lower() == "k" else 1, -_piece_val(item[1]), item[0]))
    if len(targets) >= 2:
        # Avoid claiming "fork" when attacking two defended low-value pawns
        meaningful = [t for t in targets if t[1].lower() == "k" or _piece_val(t[1]) >= 3 or not _is_defended(pos_after, t[0], victim_color)]
        if len(meaningful) >= 2:
            # Make sure at least one non-king target is worth >= 3 (or two undefended pawns)
            non_king = [t for t in meaningful if t[1].lower() != "k"]
            if attacks_king and non_king and (_piece_val(non_king[0][1]) >= 3 or not _is_defended(pos_after, non_king[0][0], victim_color)):
                return meaningful[:2], True
            if len(non_king) >= 2 and (_piece_val(non_king[0][1]) >= 3 or _piece_val(non_king[1][1]) >= 3):
                return non_king[:2], False
    return [], attacks_king


def _undeveloped_minor_count(pos: Position, color: str) -> int:
    count = 0
    for sq in HOME_MINOR_SQ[color]:
        p = pos.board[sq]
        if p is not None and piece_color(p) == color and p.lower() in ("n", "b"):
            count += 1
    return count


def _had_castling_rights(pos: Position, color: str) -> bool:
    if pos.castling == "-":
        return False
    return ("K" in pos.castling or "Q" in pos.castling) if color == "w" else ("k" in pos.castling or "q" in pos.castling)


def _newly_defended_piece(pos_before: Position, pos_after: Position, mover_color: str, moved_to_sq: int) -> tuple[int, str] | None:
    """Find a friendly piece attacked by the opponent that the moved piece now defends."""
    enemy = _enemy(mover_color)
    defended_now = _attacked_squares_by_piece(pos_after, moved_to_sq)
    candidates: list[tuple[int, str]] = []
    for sq in defended_now:
        p = pos_after.board[sq]
        if p is None or piece_color(p) != mover_color or p.lower() == "k":
            continue
        if _attackers_of(pos_before, sq, enemy):
            if not _is_defended(pos_before, sq, mover_color):
                candidates.append((sq, p))
    if not candidates:
        return None
    candidates.sort(key=lambda item: -_piece_val(item[1]))
    return candidates[0]


def _highest_hanging_friendly(pos: Position, owner: str) -> tuple[int, str, str | None] | None:
    """Return the highest-value undefended piece of `owner` currently attacked by the enemy."""
    enemy = _enemy(owner)
    found: list[tuple[int, int, str, str | None]] = []
    for sq, p in enumerate(pos.board):
        if p is None or piece_color(p) != owner or p.lower() == "k":
            continue
        attackers = _attackers_of(pos, sq, enemy)
        if not attackers:
            continue
        min_atk_sq, min_atk_p = min(attackers, key=lambda a: _piece_val(a[1]))
        val = _piece_val(p)
        atk_val = _piece_val(min_atk_p)
        if not _is_defended(pos, sq, owner) or (atk_val < val):
            found.append((val, sq, p, min_atk_p))
    if not found:
        return None
    found.sort(key=lambda item: (-item[0], item[1]))
    _, sq, p, _ = found[0]
    return sq, p, None


def _build_line_payload(pos: Position, pv_uci: list[str], label: str, max_plies: int = 6) -> dict[str, Any] | None:
    if not pv_uci:
        return None
    steps, _ = _simulate_pv(pos, pv_uci, max_plies=max_plies)
    if not steps:
        return None
    return {
        "label": label,
        "baseFen": pos.to_fen(),
        "uci": [s["uci"] for s in steps],
        "san": [s["san"] for s in steps],
    }


def _describe_best_move(
    pos_before: Position,
    best_uci: str,
    best_pv_uci: list[str],
    mover_color: str,
    b_mate: float | None,
    opp_captured_sq: int | None = None,
    opp_captured_piece: str | None = None,
) -> str | None:
    best_mv = _find_move(pos_before, best_uci)
    if best_mv is None:
        return None
    best_san = pos_before.move_to_san(best_mv)
    best_piece = pos_before.board[best_mv.from_sq]
    pos_after_best = pos_before.apply_move(best_mv)

    if pos_after_best.in_check(pos_after_best.turn) and not pos_after_best.generate_legal_moves():
        return f"{best_san} delivers checkmate."
    if b_mate is not None and b_mate > 0:
        n = max(1, int(round(b_mate)))
        return f"Forces mate in {n} starting with {best_san}."

    pv_steps, pv_end = _simulate_pv(pos_before, best_pv_uci or [best_uci], max_plies=4)
    mat_gain = _material_diff(pv_end, mover_color) - _material_diff(pos_before, mover_color)

    cap_piece, cap_sq = _captured_piece(pos_before, best_mv)
    if cap_piece is not None and cap_sq is not None:
        cap_def = _is_defended(pos_before, cap_sq, _enemy(mover_color))
        cap_val = _piece_val(cap_piece)
        atk_val = _piece_val(best_piece)
        if not cap_def and cap_val >= 3:
            return f"{best_san} wins a free {_piece_name(cap_piece)} on {sq_name(cap_sq)}."
        if cap_val >= 5 and atk_val == 3:
            return f"{best_san} wins the exchange on {sq_name(cap_sq)}."
        if not cap_def and cap_val == 1 and mat_gain >= 1:
            return f"{best_san} picks up an undefended pawn on {sq_name(cap_sq)}."
        if cap_val > atk_val and mat_gain >= 2:
            return f"{best_san} wins the {_piece_name(cap_piece)} on {sq_name(cap_sq)}."

    # Check if best move forks 2+ pieces or gives check + attacks
    fork_targets, atk_king = _detect_fork(pos_after_best, best_mv.to_sq, mover_color)
    if len(fork_targets) >= 2:
        t1, t2 = fork_targets[0], fork_targets[1]
        if atk_king:
            return f"{best_san} gives check and attacks the {_piece_name(t2[1])} on {sq_name(t2[0])}."
        return f"{best_san} forks the {_piece_name(t1[1])} on {sq_name(t1[0])} and {_piece_name(t2[1])} on {sq_name(t2[0])}."

    if mat_gain >= 2:
        if len(pv_steps) >= 2 and mat_gain == 2:
            return f"{best_san} wins the exchange over the next moves."
        return f"{best_san} wins material starting a forcing sequence."

    # Saves the piece that got captured in the played line
    if opp_captured_sq is not None and opp_captured_piece is not None:
        if best_mv.from_sq == opp_captured_sq:
            return f"{best_san} moves the {_piece_name(opp_captured_piece)} to safety."
        if opp_captured_sq in _attacked_squares_by_piece(pos_after_best, best_mv.to_sq):
            return f"{best_san} protects the {_piece_name(opp_captured_piece)} on {sq_name(opp_captured_sq)}."

    if best_mv.castle:
        return f"{best_san} castles to tuck the king away safely."
    if best_mv.promo:
        return f"{best_san} promotes the pawn to a {_piece_name(best_mv.promo)}."
    if pos_after_best.in_check(pos_after_best.turn):
        return f"{best_san} keeps the initiative with check."

    defended = _newly_defended_piece(pos_before, pos_after_best, mover_color, best_mv.to_sq)
    if defended is not None:
        d_sq, d_piece = defended
        return f"{best_san} protects the {_piece_name(d_piece)} on {sq_name(d_sq)}."

    if best_piece and best_piece.lower() in ("n", "b") and best_mv.from_sq in HOME_MINOR_SQ[mover_color]:
        return f"{best_san} develops a minor piece toward the center."
    if best_piece and best_piece.lower() == "p" and sq_name(best_mv.to_sq) in CENTER_SQUARES:
        return f"{best_san} contests the center."
    return f"{best_san} keeps the position solid and avoids tactical weaknesses."


def explain_move(
    fen_before: str,
    played_uci: str,
    fen_after: str,
    prev_ev: dict[str, Any] | None,
    curr_ev: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Return a structured plain-English explanation for a single played move."""
    if not prev_ev or not curr_ev:
        return None

    pos_before = Position.from_fen(fen_before)
    pos_after = Position.from_fen(fen_after)
    mover_color = pos_before.turn
    enemy_color = _enemy(mover_color)

    played_mv = _find_move(pos_before, played_uci)
    if played_mv is None:
        return None

    played_san = pos_before.move_to_san(played_mv)
    moved_piece = pos_before.board[played_mv.from_sq]
    moved_type = moved_piece.lower() if moved_piece else ""
    is_checkmate = pos_after.in_check(pos_after.turn) and not pos_after.generate_legal_moves()

    cls = classify_move_py(played_uci, mover_color, is_checkmate, prev_ev, curr_ev)
    if cls is None:
        return None

    key = cls["key"]
    is_error = key in ("inaccuracy", "mistake", "blunder")

    best_uci = prev_ev.get("bestMoveUci")
    best_pv_uci = list(prev_ev.get("pvUci") or ([best_uci] if best_uci else []))
    opp_uci = curr_ev.get("bestMoveUci")
    opp_pv_uci = list(curr_ev.get("pvUci") or ([opp_uci] if opp_uci else []))

    b_mate = mover_mate(prev_ev, mover_color)
    a_mate = mover_mate(curr_ev, mover_color)

    tags: list[str] = []
    detail = ""
    best_reason = ""
    punishment_line: dict[str, Any] | None = None
    best_line: dict[str, Any] | None = _build_line_payload(pos_before, best_pv_uci, "Best line", max_plies=6) if best_pv_uci else None

    # --- Immediate terminal / mate check ---
    if is_checkmate:
        return {
            "classKey": "best",
            "headline": f"{played_san} delivers checkmate!",
            "bestReason": "",
            "tags": ["checkmate"],
            "punishmentLine": None,
            "bestLine": None,
        }

    # --- Error move explanation (Inaccuracy / Mistake / Blunder) ---
    if is_error:
        punishment_line = _build_line_payload(pos_after, opp_pv_uci, "Punishment", max_plies=6) if opp_pv_uci else None
        opp_mv = _find_move(pos_after, opp_uci) if opp_uci else None
        opp_san = pos_after.move_to_san(opp_mv) if opp_mv else None
        opp_cap_piece, opp_cap_sq = _captured_piece(pos_after, opp_mv) if opp_mv else (None, None)

        # 1. Forced mate transitions
        if b_mate is not None and b_mate > 0 and not (a_mate is not None and a_mate > 0):
            n = max(1, int(round(b_mate)))
            best_san = pos_before.uci_to_san(best_uci) if best_uci else "the best move"
            detail = f"Misses mate in {n} starting with {best_san}."
            tags.append("missed-mate")
        elif not (b_mate is not None and b_mate < 0) and (a_mate is not None and a_mate < 0):
            n = max(1, int(round(abs(a_mate))))
            if opp_san:
                detail = f"Allows mate in {n} starting with {opp_san}."
            else:
                detail = f"Allows a forced mate in {n}."
            tags.append("allows-mate")
        elif b_mate is not None and b_mate > 0 and a_mate is not None and a_mate > 0 and a_mate > b_mate + 1:
            n_now = max(1, int(round(a_mate)))
            n_best = max(1, int(round(b_mate)))
            detail = f"Delays mate from M{n_best} to M{n_now}."
            tags.append("slower-mate")

        # 2. Check opponent's best reply tactics (fork, hanging piece, material drop)
        if not detail and opp_mv is not None and opp_san is not None:
            pos_after_opp = pos_after.apply_move(opp_mv)
            fork_targets, atk_king = _detect_fork(pos_after_opp, opp_mv.to_sq, enemy_color)
            pv_steps, pv_end = _simulate_pv(pos_after, opp_pv_uci or [opp_mv.uci], max_plies=4)
            mat_drop = _material_diff(pos_after, mover_color) - _material_diff(pv_end, mover_color)
            opp_attacker_val = _piece_val(pos_after.board[opp_mv.from_sq])

            if len(fork_targets) >= 2:
                t1, t2 = fork_targets[0], fork_targets[1]
                if atk_king:
                    detail = f"{opp_san} gives check and attacks the {_piece_name(t2[1])} on {sq_name(t2[0])}."
                    tags.append("check-attack")
                else:
                    detail = f"{opp_san} forks your {_piece_name(t1[1])} on {sq_name(t1[0])} and {_piece_name(t2[1])} on {sq_name(t2[0])}."
                    tags.append("fork")
            elif opp_cap_piece is not None and opp_cap_sq is not None:
                cap_def = _is_defended(pos_after, opp_cap_sq, mover_color)
                cap_val = _piece_val(opp_cap_piece)
                if opp_cap_sq == played_mv.to_sq and (not cap_def or cap_val > opp_attacker_val):
                    detail = f"Drops the {_piece_name(opp_cap_piece)} on {sq_name(opp_cap_sq)} to {opp_san}."
                    tags.append("hanging")
                elif not cap_def and (cap_val >= 3 or mat_drop >= 1):
                    detail = f"Leaves the {_piece_name(opp_cap_piece)} on {sq_name(opp_cap_sq)} undefended, dropping it to {opp_san}."
                    tags.append("hanging")
                elif cap_val > opp_attacker_val and mat_drop >= 2:
                    if cap_val == 5 and opp_attacker_val == 3:
                        detail = f"Loses the exchange to {opp_san} on {sq_name(opp_cap_sq)}."
                        tags.append("exchange")
                    else:
                        detail = f"Drops the {_piece_name(opp_cap_piece)} on {sq_name(opp_cap_sq)} to {opp_san}."
                        tags.append("hanging")
                elif mat_drop >= 2:
                    if mat_drop == 2 and cap_val == 5:
                        detail = f"Loses the exchange after {opp_san}."
                        tags.append("exchange")
                    else:
                        detail = f"Allows {opp_san}, losing material in the ensuing trade."
                        tags.append("material")
            elif mat_drop >= 2:
                # Look at first capture against mover in PV
                first_loss = next((s for s in pv_steps if s["mover"] == enemy_color and s["captured"]), None)
                if first_loss is not None:
                    detail = f"Runs into {opp_san}, dropping the {_piece_name(first_loss['captured'])} on {sq_name(first_loss['capturedSq'])}."
                else:
                    detail = f"Allows {opp_san}, winning material over the next few moves."
                tags.append("material")

        # 3. King safety, castling rights, early queen sorties, undefended piece left hanging
        if not detail:
            hanging = _highest_hanging_friendly(pos_after, mover_color)
            if hanging is not None and _piece_val(hanging[1]) >= 3:
                h_sq, h_piece, _ = hanging
                detail = f"Leaves the {_piece_name(h_piece)} on {sq_name(h_sq)} undefended."
                tags.append("hanging")
            elif moved_type == "q" and pos_before.fullmove <= 8 and _undeveloped_minor_count(pos_before, mover_color) >= 2:
                detail = f"Brings the queen out early ({played_san}) before minor pieces develop, inviting counterplay."
                tags.append("early-queen")
            elif moved_type == "k" and not played_mv.castle and _had_castling_rights(pos_before, mover_color) and pos_before.fullmove <= 20:
                detail = "Moves the king and gives up castling rights unnecessarily."
                tags.append("castling-lost")
            elif opp_mv is not None and opp_san is not None and pos_after.apply_move(opp_mv).in_check(mover_color):
                detail = f"Exposes the king to check after {opp_san}."
                tags.append("king-safety")
            elif opp_san:
                detail = f"Concedes the advantage to {opp_san}."
                tags.append("positional")
            else:
                detail = "Weakens the position compared to the engine's top choice."
                tags.append("positional")

        # Explain why bestMove was better
        if best_uci and best_uci != played_uci:
            best_reason = _describe_best_move(
                pos_before=pos_before,
                best_uci=best_uci,
                best_pv_uci=best_pv_uci,
                mover_color=mover_color,
                b_mate=b_mate,
                opp_captured_sq=opp_cap_sq,
                opp_captured_piece=opp_cap_piece,
            ) or ""

        return {
            "classKey": key,
            "headline": detail,
            "bestReason": best_reason,
            "tags": tags,
            "punishmentLine": punishment_line,
            "bestLine": best_line,
        }

    # --- Positive explanation (Best / Good) ---
    cap_piece, cap_sq = _captured_piece(pos_before, played_mv)
    best_pv_for_played = best_pv_uci if (best_uci == played_uci and best_pv_uci) else ([played_uci] + opp_pv_uci[:3])
    pv_steps, pv_end = _simulate_pv(pos_before, best_pv_for_played, max_plies=4)
    mat_gain = _material_diff(pv_end, mover_color) - _material_diff(pos_before, mover_color)

    if a_mate is not None and a_mate > 0:
        n = max(1, int(round(a_mate)))
        detail = f"Keeps a forced mate in {n}."
        tags.append("mate-threat")
    elif cap_piece is not None and cap_sq is not None:
        cap_def = _is_defended(pos_before, cap_sq, enemy_color)
        cap_val = _piece_val(cap_piece)
        atk_val = _piece_val(moved_piece)
        if not cap_def and cap_val >= 3:
            detail = f"Wins a free {_piece_name(cap_piece)} on {sq_name(cap_sq)}."
            tags.append("free-material")
        elif cap_val >= 5 and atk_val == 3:
            detail = f"Wins the exchange on {sq_name(cap_sq)}."
            tags.append("exchange")
        elif mat_gain >= 2:
            detail = f"Wins material starting with {played_san}."
            tags.append("material")
        elif cap_val == atk_val:
            detail = f"Trades evenly on {sq_name(cap_sq)}."
            tags.append("trade")
        else:
            detail = f"Captures the {_piece_name(cap_piece)} on {sq_name(cap_sq)}."
            tags.append("capture")
    elif played_mv.castle:
        detail = "Castles to tuck the king away and bring the rook into play."
        tags.append("castling")
    elif played_mv.promo:
        detail = f"Promotes the pawn to a {_piece_name(played_mv.promo)}."
        tags.append("promotion")
    else:
        fork_targets, atk_king = _detect_fork(pos_after, played_mv.to_sq, mover_color)
        if len(fork_targets) >= 2:
            t1, t2 = fork_targets[0], fork_targets[1]
            if atk_king:
                detail = f"Gives check and attacks the {_piece_name(t2[1])} on {sq_name(t2[0])}."
                tags.append("check-attack")
            else:
                detail = f"Forks the {_piece_name(t1[1])} on {sq_name(t1[0])} and {_piece_name(t2[1])} on {sq_name(t2[0])}."
                tags.append("fork")
        elif pos_after.in_check(enemy_color):
            detail = "Keeps the initiative with check."
            tags.append("check")
        else:
            # Did this move rescue an attacked piece?
            was_attacked = bool(_attackers_of(pos_before, played_mv.from_sq, enemy_color))
            now_safe = not _attackers_of(pos_after, played_mv.to_sq, enemy_color) or _is_defended(pos_after, played_mv.to_sq, mover_color)
            if was_attacked and now_safe and _piece_val(moved_piece) >= 3:
                detail = f"Moves the {_piece_name(moved_piece)} to safety on {sq_name(played_mv.to_sq)}."
                tags.append("retreat")
            else:
                defended = _newly_defended_piece(pos_before, pos_after, mover_color, played_mv.to_sq)
                if defended is not None:
                    d_sq, d_piece = defended
                    detail = f"Protects the {_piece_name(d_piece)} on {sq_name(d_sq)}."
                    tags.append("defense")
                elif moved_type in ("n", "b") and played_mv.from_sq in HOME_MINOR_SQ[mover_color]:
                    detail = f"Develops the {_piece_name(moved_piece)} toward the center."
                    tags.append("development")
                elif moved_type == "p" and sq_name(played_mv.to_sq) in CENTER_SQUARES:
                    detail = f"Controls the center with {played_san}."
                    tags.append("center")
                elif moved_type == "p" and sq_name(played_mv.to_sq) in EXTENDED_CENTER:
                    detail = f"Supports central control and avoids weakening the king."
                    tags.append("center")
                elif key == "best":
                    detail = "Top engine choice, maintaining maximum pressure and safety."
                    tags.append("best")
                else:
                    detail = "Solid move that avoids weakening the king."
                    tags.append("solid")

    return {
        "classKey": key,
        "headline": detail,
        "bestReason": "",
        "tags": tags,
        "punishmentLine": None,
        "bestLine": best_line if (best_uci and best_uci != played_uci) else None,
    }
