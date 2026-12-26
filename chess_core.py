"""Pure-stdlib chess rules, FEN/SAN/UCI helpers, and Chess.com PGN parser."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
FILES = "abcdefgh"
RANKS = "12345678"
KNIGHT_DELTAS = (
    (1, 2),
    (2, 1),
    (2, -1),
    (1, -2),
    (-1, -2),
    (-2, -1),
    (-2, 1),
    (-1, 2),
)
ORTHO_DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))
DIAG_DIRS = ((1, 1), (1, -1), (-1, 1), (-1, -1))
RESULTS = {"1-0", "0-1", "1/2-1/2", "*"}

_TAG_RE = re.compile(r'^\s*\[([A-Za-z0-9_]+)\s+"((?:\\.|[^"\\])*)"\]\s*$')
_CLK_RE = re.compile(r"\[%clk\s+([0-9]+:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]+)?)?)\]")


def sq_name(sq: int) -> str:
    return FILES[sq & 7] + RANKS[sq >> 3]


def sq_index(name: str) -> int:
    if len(name) != 2:
        return -1
    f = FILES.find(name[0])
    r = RANKS.find(name[1])
    if f < 0 or r < 0:
        return -1
    return (r << 3) | f


def piece_color(ch: str | None) -> str | None:
    if not ch:
        return None
    return "w" if ch.isupper() else "b"


@dataclass
class Move:
    from_sq: int
    to_sq: int
    promo: str | None = None
    ep: bool = False
    castle: bool = False

    @property
    def uci(self) -> str:
        return sq_name(self.from_sq) + sq_name(self.to_sq) + (self.promo or "")


@dataclass
class Position:
    board: list[str | None]
    turn: str = "w"
    castling: str = "KQkq"
    ep: str = "-"
    halfmove: int = 0
    fullmove: int = 1

    def clone(self) -> Position:
        return Position(
            board=self.board.copy(),
            turn=self.turn,
            castling=self.castling,
            ep=self.ep,
            halfmove=self.halfmove,
            fullmove=self.fullmove,
        )

    @classmethod
    def from_fen(cls, fen: str) -> Position:
        parts = fen.strip().split()
        if len(parts) < 2:
            raise ValueError(f"Invalid FEN: {fen!r}")
        rows = parts[0].split("/")
        if len(rows) != 8:
            raise ValueError(f"Invalid FEN ranks: {fen!r}")
        board: list[str | None] = [None] * 64
        for r_idx, row in enumerate(rows):
            rank = 7 - r_idx
            file = 0
            for ch in row:
                if "1" <= ch <= "8":
                    file += int(ch)
                elif ch in "PNBRQKpnbrqk":
                    if file >= 8:
                        raise ValueError(f"FEN rank overflow: {fen!r}")
                    board[(rank << 3) | file] = ch
                    file += 1
                else:
                    raise ValueError(f"Invalid FEN piece {ch!r} in {fen!r}")
            if file != 8:
                raise ValueError(f"FEN rank width != 8: {fen!r}")
        turn = parts[1]
        if turn not in ("w", "b"):
            raise ValueError(f"Invalid FEN side to move: {turn!r}")
        castling = parts[2] if len(parts) > 2 else "-"
        ep = parts[3] if len(parts) > 3 else "-"
        halfmove = int(parts[4]) if len(parts) > 4 else 0
        fullmove = int(parts[5]) if len(parts) > 5 else 1
        return cls(board=board, turn=turn, castling=castling, ep=ep, halfmove=halfmove, fullmove=fullmove)

    def to_fen(self) -> str:
        rows: list[str] = []
        for rank in range(7, -1, -1):
            empty = 0
            row_chars: list[str] = []
            for file in range(8):
                p = self.board[(rank << 3) | file]
                if p is None:
                    empty += 1
                else:
                    if empty:
                        row_chars.append(str(empty))
                        empty = 0
                    row_chars.append(p)
            if empty:
                row_chars.append(str(empty))
            rows.append("".join(row_chars))
        return f"{'/'.join(rows)} {self.turn} {self.castling or '-'} {self.ep or '-'} {self.halfmove} {self.fullmove}"

    def is_square_attacked(self, sq: int, by_color: str) -> bool:
        r = sq >> 3
        f = sq & 7
        board = self.board

        # Pawns
        pawn_dir = -1 if by_color == "w" else 1
        pawn_char = "P" if by_color == "w" else "p"
        nr = r + pawn_dir
        if 0 <= nr < 8:
            for df in (-1, 1):
                nf = f + df
                if 0 <= nf < 8 and board[(nr << 3) | nf] == pawn_char:
                    return True

        # Knights
        knight_char = "N" if by_color == "w" else "n"
        for df, dr in KNIGHT_DELTAS:
            nf = f + df
            nr = r + dr
            if 0 <= nf < 8 and 0 <= nr < 8 and board[(nr << 3) | nf] == knight_char:
                return True

        # King
        king_char = "K" if by_color == "w" else "k"
        for df in (-1, 0, 1):
            for dr in (-1, 0, 1):
                if df == 0 and dr == 0:
                    continue
                nf = f + df
                nr = r + dr
                if 0 <= nf < 8 and 0 <= nr < 8 and board[(nr << 3) | nf] == king_char:
                    return True

        # Rooks / Queens
        rq = ("R", "Q") if by_color == "w" else ("r", "q")
        for df, dr in ORTHO_DIRS:
            nf, nr = f + df, r + dr
            while 0 <= nf < 8 and 0 <= nr < 8:
                p = board[(nr << 3) | nf]
                if p is not None:
                    if p in rq:
                        return True
                    break
                nf += df
                nr += dr

        # Bishops / Queens
        bq = ("B", "Q") if by_color == "w" else ("b", "q")
        for df, dr in DIAG_DIRS:
            nf, nr = f + df, r + dr
            while 0 <= nf < 8 and 0 <= nr < 8:
                p = board[(nr << 3) | nf]
                if p is not None:
                    if p in bq:
                        return True
                    break
                nf += df
                nr += dr

        return False

    def in_check(self, color: str | None = None) -> bool:
        side = self.turn if color is None else color
        enemy = "b" if side == "w" else "w"
        king_char = "K" if side == "w" else "k"
        try:
            king_sq = self.board.index(king_char)
        except ValueError:
            return False
        return self.is_square_attacked(king_sq, enemy)

    def apply_move(self, move: Move) -> Position:
        nxt = self.clone()
        nxt.turn = "b" if self.turn == "w" else "w"
        nxt.ep = "-"
        nxt.halfmove = self.halfmove + 1
        nxt.fullmove = self.fullmove + (1 if self.turn == "b" else 0)

        board = nxt.board
        p = board[move.from_sq]
        if p is None:
            raise ValueError(f"No piece on {sq_name(move.from_sq)}")
        ptype = p.lower()
        captured = board[move.to_sq]

        if ptype == "p" or captured is not None or move.ep:
            nxt.halfmove = 0

        board[move.from_sq] = None
        if move.ep:
            cap_sq = ((move.from_sq >> 3) << 3) | (move.to_sq & 7)
            board[cap_sq] = None
        if move.castle:
            if move.to_sq == 6:
                board[5], board[7] = board[7], None
            elif move.to_sq == 2:
                board[3], board[0] = board[0], None
            elif move.to_sq == 62:
                board[61], board[63] = board[63], None
            elif move.to_sq == 58:
                board[59], board[56] = board[56], None

        if move.promo:
            board[move.to_sq] = move.promo.upper() if self.turn == "w" else move.promo.lower()
        else:
            board[move.to_sq] = p

        if ptype == "p" and abs((move.to_sq >> 3) - (move.from_sq >> 3)) == 2:
            ep_rank = ((move.from_sq >> 3) + (move.to_sq >> 3)) // 2
            nxt.ep = sq_name((ep_rank << 3) | (move.from_sq & 7))

        cr = "" if nxt.castling == "-" else nxt.castling
        if move.from_sq == 4 or move.to_sq == 4:
            cr = cr.replace("K", "").replace("Q", "")
        if move.from_sq == 60 or move.to_sq == 60:
            cr = cr.replace("k", "").replace("q", "")
        if move.from_sq == 7 or move.to_sq == 7:
            cr = cr.replace("K", "")
        if move.from_sq == 0 or move.to_sq == 0:
            cr = cr.replace("Q", "")
        if move.from_sq == 63 or move.to_sq == 63:
            cr = cr.replace("k", "")
        if move.from_sq == 56 or move.to_sq == 56:
            cr = cr.replace("q", "")
        nxt.castling = cr or "-"
        return nxt

    def generate_legal_moves(self) -> list[Move]:
        us = self.turn
        them = "b" if us == "w" else "w"
        board = self.board
        pseudo: list[Move] = []
        ep_sq = sq_index(self.ep) if self.ep != "-" else -1

        for sq in range(64):
            p = board[sq]
            if p is None or piece_color(p) != us:
                continue
            r = sq >> 3
            f = sq & 7
            ptype = p.lower()

            if ptype == "p":
                direction = 1 if us == "w" else -1
                start_rank = 1 if us == "w" else 6
                promo_rank = 7 if us == "w" else 0
                nr = r + direction
                if 0 <= nr < 8:
                    one = (nr << 3) | f
                    if board[one] is None:
                        if nr == promo_rank:
                            for pr in ("q", "r", "b", "n"):
                                pseudo.append(Move(sq, one, promo=pr))
                        else:
                            pseudo.append(Move(sq, one))
                            if r == start_rank:
                                two = ((r + 2 * direction) << 3) | f
                                if board[two] is None:
                                    pseudo.append(Move(sq, two))
                    for df in (-1, 1):
                        nf = f + df
                        if 0 <= nf < 8:
                            to_sq = (nr << 3) | nf
                            target = board[to_sq]
                            if target is not None and piece_color(target) == them:
                                if nr == promo_rank:
                                    for pr in ("q", "r", "b", "n"):
                                        pseudo.append(Move(sq, to_sq, promo=pr))
                                else:
                                    pseudo.append(Move(sq, to_sq))
                            elif to_sq == ep_sq:
                                pseudo.append(Move(sq, to_sq, ep=True))
            elif ptype == "n":
                for df, dr in KNIGHT_DELTAS:
                    nf, nr = f + df, r + dr
                    if 0 <= nf < 8 and 0 <= nr < 8:
                        to_sq = (nr << 3) | nf
                        if piece_color(board[to_sq]) != us:
                            pseudo.append(Move(sq, to_sq))
            elif ptype == "k":
                for df in (-1, 0, 1):
                    for dr in (-1, 0, 1):
                        if df == 0 and dr == 0:
                            continue
                        nf, nr = f + df, r + dr
                        if 0 <= nf < 8 and 0 <= nr < 8:
                            to_sq = (nr << 3) | nf
                            if piece_color(board[to_sq]) != us:
                                pseudo.append(Move(sq, to_sq))
                if us == "w" and sq == 4 and not self.is_square_attacked(4, "b"):
                    if (
                        "K" in self.castling
                        and board[5] is None
                        and board[6] is None
                        and board[7] == "R"
                        and not self.is_square_attacked(5, "b")
                        and not self.is_square_attacked(6, "b")
                    ):
                        pseudo.append(Move(4, 6, castle=True))
                    if (
                        "Q" in self.castling
                        and board[3] is None
                        and board[2] is None
                        and board[1] is None
                        and board[0] == "R"
                        and not self.is_square_attacked(3, "b")
                        and not self.is_square_attacked(2, "b")
                    ):
                        pseudo.append(Move(4, 2, castle=True))
                if us == "b" and sq == 60 and not self.is_square_attacked(60, "w"):
                    if (
                        "k" in self.castling
                        and board[61] is None
                        and board[62] is None
                        and board[63] == "r"
                        and not self.is_square_attacked(61, "w")
                        and not self.is_square_attacked(62, "w")
                    ):
                        pseudo.append(Move(60, 62, castle=True))
                    if (
                        "q" in self.castling
                        and board[59] is None
                        and board[58] is None
                        and board[57] is None
                        and board[56] == "r"
                        and not self.is_square_attacked(59, "w")
                        and not self.is_square_attacked(58, "w")
                    ):
                        pseudo.append(Move(60, 58, castle=True))
            else:
                dirs: tuple[tuple[int, int], ...]
                if ptype == "b":
                    dirs = DIAG_DIRS
                elif ptype == "r":
                    dirs = ORTHO_DIRS
                else:
                    dirs = ORTHO_DIRS + DIAG_DIRS
                for df, dr in dirs:
                    nf, nr = f + df, r + dr
                    while 0 <= nf < 8 and 0 <= nr < 8:
                        to_sq = (nr << 3) | nf
                        target = board[to_sq]
                        if target is None:
                            pseudo.append(Move(sq, to_sq))
                        else:
                            if piece_color(target) == them:
                                pseudo.append(Move(sq, to_sq))
                            break
                        nf += df
                        nr += dr

        king_char = "K" if us == "w" else "k"
        legal: list[Move] = []
        for mv in pseudo:
            nxt = self.apply_move(mv)
            try:
                k_sq = nxt.board.index(king_char)
            except ValueError:
                continue
            if not nxt.is_square_attacked(k_sq, them):
                legal.append(mv)
        return legal

    def move_to_san(self, move: Move, legal_moves: list[Move] | None = None) -> str:
        all_legal = self.generate_legal_moves() if legal_moves is None else legal_moves
        p = self.board[move.from_sq]
        if p is None:
            return move.uci
        ptype = p.lower()
        is_capture = self.board[move.to_sq] is not None or move.ep

        if move.castle:
            san = "O-O" if (move.to_sq & 7) == 6 else "O-O-O"
        elif ptype == "p":
            if is_capture:
                san = f"{FILES[move.from_sq & 7]}x{sq_name(move.to_sq)}"
            else:
                san = sq_name(move.to_sq)
            if move.promo:
                san += f"={move.promo.upper()}"
        else:
            san = ptype.upper()
            peers = [
                other
                for other in all_legal
                if other.uci != move.uci
                and other.to_sq == move.to_sq
                and self.board[other.from_sq] == p
            ]
            if peers:
                same_file = any((o.from_sq & 7) == (move.from_sq & 7) for o in peers)
                same_rank = any((o.from_sq >> 3) == (move.from_sq >> 3) for o in peers)
                if not same_file:
                    san += FILES[move.from_sq & 7]
                elif not same_rank:
                    san += RANKS[move.from_sq >> 3]
                else:
                    san += sq_name(move.from_sq)
            if is_capture:
                san += "x"
            san += sq_name(move.to_sq)

        nxt = self.apply_move(move)
        if nxt.in_check(nxt.turn):
            replies = nxt.generate_legal_moves()
            san += "#" if not replies else "+"
        return san

    def parse_san(self, raw_san: str, legal_moves: list[Move] | None = None) -> Move:
        token = raw_san.strip()
        if not token:
            raise ValueError("Empty move token")
        # Normalize Chess.com/zero castling and strip annotations/check markers
        norm = token.replace("0-0-0", "O-O-O").replace("0-0", "O-O")
        norm = re.sub(r"[+#!?]+$", "", norm)

        all_legal = self.generate_legal_moves() if legal_moves is None else legal_moves
        # Direct match against generated SAN (stripped of check/mate suffix)
        for mv in all_legal:
            san = self.move_to_san(mv, all_legal)
            if re.sub(r"[+#]+$", "", san) == norm:
                return mv

        # Fallback: UCI notation or slightly loose SAN
        low = norm.lower()
        for mv in all_legal:
            if mv.uci == low:
                return mv

        # Loose pawn promotion like e8Q (without '=')
        m_promo = re.fullmatch(r"([a-h](?:x[a-h])?[18])([qrbnQRBN])", norm)
        if m_promo:
            with_eq = f"{m_promo.group(1)}={m_promo.group(2).upper()}"
            for mv in all_legal:
                san = re.sub(r"[+#]+$", "", self.move_to_san(mv, all_legal))
                if san == with_eq:
                    return mv

        raise ValueError(f"Illegal or unrecognized SAN move {raw_san!r} at FEN {self.to_fen()}")

    def pv_uci_to_san(self, pv_uci: list[str], max_plies: int = 12) -> list[str]:
        cur = self
        out: list[str] = []
        for uci in pv_uci[:max_plies]:
            if uci == "0000" or len(uci) < 4:
                break
            legal = cur.generate_legal_moves()
            matched = next((m for m in legal if m.uci == uci.lower()), None)
            if matched is None:
                break
            out.append(cur.move_to_san(matched, legal))
            cur = cur.apply_move(matched)
        return out

    def uci_to_san(self, uci: str) -> str | None:
        if not uci or uci == "0000":
            return None
        legal = self.generate_legal_moves()
        matched = next((m for m in legal if m.uci == uci.lower()), None)
        if matched is None:
            return None
        return self.move_to_san(matched, legal)

    def game_status(self) -> str:
        """Returns 'playing', 'checkmate', 'stalemate', or 'insufficient'."""
        legal = self.generate_legal_moves()
        if not legal:
            return "checkmate" if self.in_check(self.turn) else "stalemate"
        # Minimal insufficient material check
        pieces = [p for p in self.board if p is not None and p.lower() != "k"]
        if not pieces:
            return "insufficient"
        if len(pieces) == 1 and pieces[0].lower() in ("b", "n"):
            return "insufficient"
        return "playing"


@dataclass
class ParsedMove:
    ply: int
    san: str
    uci: str
    fen_after: str
    color: str  # 'w' or 'b'
    move_number: int
    in_check: bool
    is_checkmate: bool
    clock: str | None = None
    comment: str | None = None


@dataclass
class ParsedGame:
    headers: dict[str, str] = field(default_factory=dict)
    initial_fen: str = START_FEN
    moves: list[ParsedMove] = field(default_factory=list)
    positions: list[str] = field(default_factory=list)  # len == len(moves) + 1
    result: str = "*"
    pgn_hash: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "headers": self.headers,
            "initialFen": self.initial_fen,
            "result": self.result,
            "pgnHash": self.pgn_hash,
            "totalPlies": len(self.moves),
            "positions": self.positions,
            "moves": [
                {
                    "ply": m.ply,
                    "san": m.san,
                    "uci": m.uci,
                    "fenAfter": m.fen_after,
                    "color": m.color,
                    "moveNumber": m.move_number,
                    "inCheck": m.in_check,
                    "isCheckmate": m.is_checkmate,
                    "clock": m.clock,
                    "comment": m.comment,
                }
                for m in self.moves
            ],
        }


def _tokenize_movetext(text: str) -> list[tuple[str, str]]:
    """Tokenize PGN movetext into (kind, value) tuples.

    Kinds: 'move', 'comment', 'result'.
    Properly strips nested variations (...) and semicolon line comments.
    """
    tokens: list[tuple[str, str]] = []
    i = 0
    n = len(text)
    variation_depth = 0

    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue

        # Brace comment {...}
        if ch == "{":
            end = text.find("}", i + 1)
            if end == -1:
                comment_body = text[i + 1 :].strip()
                i = n
            else:
                comment_body = text[i + 1 : end].strip()
                i = end + 1
            if variation_depth == 0 and comment_body:
                tokens.append(("comment", comment_body))
            continue

        # Semicolon line comment
        if ch == ";":
            end = text.find("\n", i + 1)
            if end == -1:
                i = n
            else:
                i = end + 1
            continue

        # RAV variations (...)
        if ch == "(":
            variation_depth += 1
            i += 1
            continue
        if ch == ")":
            if variation_depth > 0:
                variation_depth -= 1
            i += 1
            continue

        if variation_depth > 0:
            i += 1
            continue

        # Read bare token
        start = i
        while i < n and not text[i].isspace() and text[i] not in "{}();":
            i += 1
        tok = text[start:i]
        if not tok:
            continue

        # Skip NAGs like $1, $2
        if tok.startswith("$") and tok[1:].isdigit():
            continue

        # Game result token
        if tok in RESULTS:
            tokens.append(("result", tok))
            break

        # Move number prefixes (e.g., "1.", "1...", "12.e4", "12...Nf6", "...")
        if tok in (".", "..", "..."):
            continue
        stripped = re.sub(r"^\d+\.+", "", tok)
        if not stripped:
            continue
        # Remove leading ellipsis if attached
        stripped = stripped.lstrip(".")
        if not stripped:
            continue
        if stripped in RESULTS:
            tokens.append(("result", stripped))
            break

        tokens.append(("move", stripped))

    return tokens


def parse_pgn(raw_pgn: str) -> ParsedGame:
    """Parse a single Chess.com / standard PGN game into headers, FENs, and moves."""
    if not raw_pgn or not raw_pgn.strip():
        raise ValueError("PGN input is empty")

    text = raw_pgn.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff").strip()
    headers: dict[str, str] = {}
    movetext_lines: list[str] = []
    in_headers = True

    for line in text.split("\n"):
        if in_headers:
            m = _TAG_RE.match(line)
            if m:
                key = m.group(1)
                val = m.group(2).replace('\\"', '"').replace("\\\\", "\\")
                headers[key] = val
                continue
            if not line.strip():
                if headers:
                    in_headers = False
                continue
            # First non-header, non-empty line starts movetext
            in_headers = False
            movetext_lines.append(line)
        else:
            # Stop if a second PGN game starts
            if _TAG_RE.match(line) and movetext_lines:
                break
            movetext_lines.append(line)

    movetext = "\n".join(movetext_lines).strip()
    initial_fen = START_FEN
    if headers.get("SetUp") == "1" and headers.get("FEN"):
        initial_fen = headers["FEN"].strip()
    elif headers.get("FEN"):
        initial_fen = headers["FEN"].strip()

    pos = Position.from_fen(initial_fen)
    initial_fen = pos.to_fen()
    positions = [initial_fen]
    parsed_moves: list[ParsedMove] = []
    result = headers.get("Result", "*")
    if result not in RESULTS:
        result = "*"

    tokens = _tokenize_movetext(movetext)
    ply = 0
    for kind, val in tokens:
        if kind == "result":
            result = val
            break
        if kind == "comment":
            if parsed_moves:
                clk_match = _CLK_RE.search(val)
                if clk_match:
                    parsed_moves[-1].clock = clk_match.group(1)
                clean_comment = _CLK_RE.sub("", val).strip()
                # Also drop other {[%...]} tags like [%eval ...] from visible prose
                clean_comment = re.sub(r"\[%[^\]]*\]", "", clean_comment).strip()
                if clean_comment:
                    if parsed_moves[-1].comment:
                        parsed_moves[-1].comment += " " + clean_comment
                    else:
                        parsed_moves[-1].comment = clean_comment
            continue

        legal = pos.generate_legal_moves()
        mv = pos.parse_san(val, legal)
        san = pos.move_to_san(mv, legal)
        color = pos.turn
        move_number = pos.fullmove
        nxt = pos.apply_move(mv)
        fen_after = nxt.to_fen()
        in_check = nxt.in_check(nxt.turn)
        is_checkmate = in_check and len(nxt.generate_legal_moves()) == 0
        ply += 1

        parsed_moves.append(
            ParsedMove(
                ply=ply,
                san=san,
                uci=mv.uci,
                fen_after=fen_after,
                color=color,
                move_number=move_number,
                in_check=in_check,
                is_checkmate=is_checkmate,
            )
        )
        positions.append(fen_after)
        pos = nxt

    # Compute canonical hash from initial FEN + UCI move sequence
    hash_payload = initial_fen + "|" + " ".join(m.uci for m in parsed_moves)
    pgn_hash = hashlib.sha256(hash_payload.encode("utf-8")).hexdigest()[:16]

    return ParsedGame(
        headers=headers,
        initial_fen=initial_fen,
        moves=parsed_moves,
        positions=positions,
        result=result,
        pgn_hash=pgn_hash,
    )
