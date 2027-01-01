# Architecture

ChessReview is a small, zero-dependency, local-first web app designed to keep everything easy to read, audit, and run offline.

## Components

- **`chessreview/server.py` (Local HTTP + SSE Server):**
  - Entry point via `python3 -m chessreview` (or `./run.sh`).
  - Binds to `127.0.0.1` only using Python's `ThreadingHTTPServer` and serves frontend files from `web/`.
  - Discovers a usable UCI engine binary in priority order relative to the repo root (`--engine`, `CHESS_ENGINE_PATH`, `config.json`, `./engines/ChessEngine`, `../ChessEngine`, `stockfish` on `PATH`).
  - Manages a single active analysis worker thread per review job, caches completed reviews in memory (`pgnHash:movetimeMs`), handles cancellation cleanly, and streams evaluations to the browser via Server-Sent Events (`/api/review/stream`).
- **`chessreview/uci_client.py` (UCI Subprocess Wrapper):**
  - Spawns the configured UCI engine binary over stdin/stdout pipes (`stderr` drained safely in a background thread).
  - Polls with short read ticks for responsive cancellation while honoring generous total deadlines for `uciok`, `readyok`, and `bestmove`.
- **`chessreview/chess_core.py` (Rules & PGN Parser):**
  - Pure-Python chess representation (`Position`, `Move`), legal move generation, FEN/SAN/UCI conversions, terminal state detection (checkmate, stalemate, insufficient material), and Chess.com/Lichess PGN parsing (headers, `{[%clk ...]}`, comments, variations, NAGs, zero-castling).
- **`chessreview/explainer.py` (Tactical & Positional Explainer):**
  - Deterministic offline analyzer that compares `fen_before`, `played_move`, `fen_after`, and the engine's principal variation lines to emit concise plain-English explanations (forced mates, missed/allowed mates, hanging pieces, forks, castling, development, center control) plus previewable punishment/best lines.
- **`web/ui_logic.js` (Pure Frontend Display Logic):**
  - Dependency-free helpers shared by the browser and JS unit tests: White-perspective mate/centipawn display formatting (`M7`, `-M7`, `+1.6`, `"Missed mate in 7"`), tanh Eval Graph scaling, estimated accuracy calculation from centipawn loss, critical-moment navigation, and client-side retry-mode move checking.
- **`web/index.html`, `web/styles.css`, `web/app.js` (Browser UI):**
  - Renders the responsive board with original inline SVG pieces, best-move arrow below pieces, corner classification badge, wider eval bar, dark Eval Graph, collapsible Import PGN card, Web Audio API sound synthesizer, theme/board palette switching, keyboard shortcuts, line preview/watch playback, and retry mode.

## Data Flow

```text
Browser (index.html / app.js / ui_logic.js)
  │
  ├─ POST /api/review/start  { pgn, movetimeMs }
  │    └─ chess_core.parse_pgn() → cache lookup or spawn worker thread
  │
  ├─ GET /api/review/stream?jobId=<id>  (SSE)
  │    └─ for each position:
  │         uci_client ("position fen ...", "go movetime <ms>")
  │         → normalize evalCp / mateIn to White's perspective
  │         → explainer.explain_move() attaches plain-English note + PV lines
  │         → stream `eval` event to browser
  │
  └─ POST /api/review/cancel  { jobId }
       └─ sends "stop" and terminates active worker cleanly
```

## Privacy & Boundaries

- All HTTP endpoints are served locally on `127.0.0.1` with zero external runtime calls.
- `try best move` retry mode, animations, sounds, Eval Graph, and theme preferences run 100% in the browser without calling the engine.
- Local paths (`config.json`) and optional cloned engines (`engines/`) stay git-ignored.
