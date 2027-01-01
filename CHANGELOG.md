# Changelog

All notable changes to ChessReview are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] - 2027-01-01

### Changed
- Reorganized repository layout into `chessreview/` (runnable as `python3 -m chessreview`), `web/` (frontend assets), and `.github/` (`CONTRIBUTING.md`, `SECURITY.md`).
- Launch command `python server.py` is replaced by `./run.sh` or `python3 -m chessreview`.
- Updated `run.sh`, scripts, tests, and documentation paths to match the new layout.

### Removed
- Removed unused Unicode glyph constants (`SOLID_*`, `PIECE_GLYPHS`) from `web/app.js` and the unused `--graph-fill-neg` CSS variable from `web/styles.css`.

### Fixed
- Made `tests/test_ui_logic.js` output portable across both JavaScriptCore (`print`) and Node.js (`console.log`) so CI passes on Node.

### Added
- Original SVG brand assets: `docs/images/logo.svg`, `logo-light.svg`, `logo-wordmark.svg`, `logo-wordmark-light.svg`, and `social-preview.svg` (1280×640).
- Pure-SVG animated demo (`docs/images/chessreview-demo.svg`) with `prefers-reduced-motion` static fallback, driven by a real-engine snapshot (`docs/data/sample-review.json`) of the built-in fake sample game.
- `scripts/make_readme_animation.py` (`--analyze` and SVG build modes) with self-checks comparing plies, classifications, and accuracy against the JSON snapshot.
- Redesigned `README.md` with dark/light `<picture>` hero, animated demo caption, and Mermaid data-flow diagram.

## [0.1.0] - 2026-12-26

### Added
- **Local HTTP + SSE backend** (`server.py`, `uci_client.py`) using only the Python 3.10+ standard library, bound to `127.0.0.1`.
- **Pure-Python chess core & PGN parser** (`chess_core.py`) supporting Chess.com and Lichess headers, `{[%clk ...]}`, prose comments, variations, NAGs, castling (`O-O` / `0-0`), en passant, promotions, and check/checkmate detection.
- **Deterministic tactical & positional explainer** (`explainer.py`) producing plain-English "Why?" notes for mate threats, hanging pieces, forks, castling, development, and center control.
- **Ordered UCI engine auto-discovery** (`--engine`, `CHESS_ENGINE_PATH`, `config.json`, `./engines/ChessEngine/engine/build/engine`, `../ChessEngine/engine/build/engine`, `stockfish` on `PATH`) with friendly missing-engine guidance and optional `scripts/setup_engine.sh` helper (`--dry-run`, `--help`).
- **Interactive offline review UI** (`index.html`, `styles.css`, `app.js`, `ui_logic.js`):
  - White-perspective mate (`M7` / `-M7`, `"Missed mate in N"`, `"Allowed mate in N"`) and 1-decimal centipawn formatting.
  - Dark tanh-scaled clickable/draggable Eval Graph with zero line, cursor, critical dots, and tooltips.
  - Move list with soft top fade mask, consistent icon-and-colour badges, and White/Black estimated accuracy derived from centipawn loss.
  - Original inline SVG pieces with soft shadow, best-move arrow rendered below pieces, corner classification badge, and `150ms` slide / capture fade / check pulse animations (respecting `prefers-reduced-motion`).
  - Synthesized Web Audio API sounds with `localStorage`-persisted mute toggle.
  - Dark (default) and Light UI themes plus Green, Brown, and Blue board palettes.
  - Full keyboard shortcuts (`←`/`→`, `Home`/`End`, `↑`/`↓`, `Space`, `F`, `A`, `M`, `Esc`, `?` help dialog), critical-moment buttons, PV line preview/watch playback, and client-side "Try best move" retry mode.
- **Engine-free tests** (`tests/test_smoke.py`, `tests/test_logic.py`, `tests/test_engine_discovery.py`, `tests/test_ui_logic.js`).
- **Documentation & launcher** (`README.md`, `config.example.json`, `run.sh`, `LICENSE`, `docs/ARCHITECTURE.md`, `CONTRIBUTING.md`, `SECURITY.md`).
